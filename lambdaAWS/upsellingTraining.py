import pandas as pd
import ast
import numpy as np
from itertools import chain
import os
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import association_rules, fpgrowth
from typing import Dict, List, Literal, Optional
import json
from dotenv import load_dotenv
import time
import pymysql
from sqlalchemy import create_engine


'''
lambda handler
-------------------------------------------------------------------------------
'''

def lambda_handler(event, context):
    """
    Lambda function handler.

    Args:
        event (Dict): The event data passed to the Lambda function.
        context (object): The context object passed to the Lambda function.

    Returns:
        Dict: A dictionary containing the status code and if training succeeded.
    """
    client_id = event["client_id"]

    return {
        "statusCode" : 200,
        "trained" : json.dumps(runTraining(client_id))
    }


def getSQLConnection() -> pymysql.connections.Connection:
    """
    Get a SQL database connection.

    Returns:
        pymysql.connections.Connection: A connection object for the SQL database.
    """
    load_dotenv()

    return pymysql.connect(
        host=os.environ.get("host"),
        user=os.environ.get("user"),
        password=os.environ.get("password"),
        database=os.environ.get("database"))


def SQLConnectionClose(connector) -> bool:
    """
    Close the SQL database connection.

    Args:
        connector (pymysql.connections.Connection): The connection object to be closed.

    Returns:
        bool: True if the connection is closed successfully, False otherwise.
    """
    connector.close()

    return True

'''
Insert association rules and prices into database:
-------------------------------------------------------------------------------
'''


def runFPGrowthTraining(
    client_id : int, 
    connection : pymysql.connections.Connection
    ) -> bool:
    """
    Run FPGrowth training to generate association rules.

    Args:
        client_id (int): The client ID for which the training is performed.
        connection (pymysql.connections.Connection): The connection object to the SQL database.

    Returns:
        bool: True if the training is successful, False otherwise.
    """
    cursor = connection.cursor()

    select_query = f"SELECT * FROM orders WHERE client_id='{client_id}'"
    cursor.execute(select_query)

    rows = cursor.fetchall()
    column_names = [desc[0] for desc in cursor.description]
    df = pd.DataFrame(rows, columns=column_names)

    cursor.close()

    df = df[df["quantity"] > 0]
    product_count = len(df.product_id.unique())

    df_new = pd.DataFrame(np.repeat(df.values, df.quantity, axis=0))
    df_new.columns = df.columns

    group_orders = df_new.groupby("order_id")
    dataset = [list(group["product_id"].values) for _, group in group_orders]

    te = TransactionEncoder()
    try:
        te_ary = te.fit(dataset).transform(dataset)
    except TypeError:
        dataset = [
            list(group["product_name"].values) for _, group in group_orders
        ]
        te_ary = te.fit(dataset).transform(dataset)

    df = pd.DataFrame(te_ary, columns=te.columns_)

    frequent_itemset = fpgrowth(
        df, min_support=1 / product_count, use_colnames=True
    )

    rules = association_rules(frequent_itemset, metric="lift", min_threshold=1)

    rules["consequents"] = rules["consequents"].apply(set)
    rules["antecedents"] = rules["antecedents"].apply(set)

    cursor = connection.cursor()

    cursor.execute(f"DELETE FROM association_rules WHERE client_id='{client_id}'")

    connection.commit()

    for row in rules.itertuples(index=False):
        insert_query = f"INSERT INTO association_rules (client_id, antecedents, " \
                       f"consequents, support, confidence, lift) VALUES " \
                       f"('{client_id}','{row.antecedents}', '{row.consequents}'," \
                       f" '{row.support}', '{row.confidence}', '{row.lift}')"
        cursor.execute(insert_query)

    connection.commit()
    cursor.close()

    return True


def runMPPTraining(
    client_id : int, 
    connection : pymysql.connections.Connection
    ) -> bool:
    """
    Run Most Popular Product (MPP) training.

    Args:
        client_id (int): The client ID for which the training is performed.
        connection (pymysql.connections.Connection): The connection object to the SQL database.

    Returns:
        bool: True if the training is successful, False otherwise.
    """
    cursor = connection.cursor()

    select_query = f"SELECT * FROM orders WHERE client_id='{client_id}'"
    cursor.execute(select_query)

    rows = cursor.fetchall()
    column_names = [desc[0] for desc in cursor.description]
    df_mpp = pd.DataFrame(rows, columns=column_names)

    cursor.close()

    quantities = [{productId : sum(list(df_mpp[df_mpp["product_id"] == productId]["quantity"])) for productId in df_mpp["product_id"].unique()}]
    
    MostPopularProduct = sorted(quantities[0], key=quantities[0].get, reverse=True)

    cursor = connection.cursor()

    for key in range(1, len(MostPopularProduct)+1):
        query = f"UPDATE products SET mpp = ('{key}') WHERE client_id = '{client_id}' AND product_id = '{MostPopularProduct[key-1]}' "
        cursor.execute(query)
    connection.commit()
    cursor.close()

    return True


def runTraining(client_id : int) -> bool:
    """
    Run the complete training process.

    Args:
        client_id (int): The client ID for which the training is performed.

    Returns:
        bool: True if the training is successful.
    """
    connection = getSQLConnection()
    runMPPTraining(client_id, connection)
    runFPGrowthTraining(client_id, connection)
    SQLConnectionClose(connection)

    return True

