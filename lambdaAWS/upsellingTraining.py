# note: removed unused imports
import pandas as pd
import numpy as np
import os
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import association_rules, fpgrowth
import json
from dotenv import load_dotenv
import pymysql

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

    select_query = "SELECT * FROM orders WHERE client_id=%s"
    cursor.execute(select_query, (client_id,))

    rows = cursor.fetchall()
    column_names = [desc[0] for desc in cursor.description]
    df = pd.DataFrame(rows, columns=column_names)

    cursor.close()

    df = df[df["quantity"] > 0]
    product_count = len(df.product_id.unique())
    if product_count == 0:
        return False

    # note: np.repeat() has no effect, as TransactionEncoder() ignores the quantity column.
    df_new = pd.DataFrame(np.repeat(df.values, df.quantity, axis=0))
    df_new.columns = df.columns

    group_orders = df_new.groupby("order_id")
    dataset = [list(group["product_id"].values) for _, group in group_orders]

    te = TransactionEncoder()
    try:
        te_ary = te.fit(dataset).transform(dataset)
    # note: fallback produces unstable rules, as upsellingAI.py uses product ID's instead 
    # of product names. 
    except TypeError:
        dataset = [
            list(group["product_name"].values) for _, group in group_orders
        ]
        te_ary = te.fit(dataset).transform(dataset)

    df = pd.DataFrame(te_ary, columns=te.columns_)

    frequent_itemset = fpgrowth(
        df, min_support= 1 / product_count, use_colnames=True
    )

    rules = association_rules(frequent_itemset, metric="lift", min_threshold=1)

    rules["consequents"] = rules["consequents"].apply(set)
    rules["antecedents"] = rules["antecedents"].apply(set)

    cursor = connection.cursor()

    insert_query = "INSERT INTO association_rules (client_id, antecedents, " \
                "consequents, support, confidence, lift) VALUES " \
                "(%s, %s, %s, %s, %s, %s)"

    # note: changed so no rules are deleted if an error occurs during insertion. 
    # This is to avoid losing all rules if a single rule fails to insert.
    try: 
        cursor.execute("DELETE FROM association_rules WHERE client_id=%s", (client_id,))

        for row in rules.itertuples(index=False):
            # str() because pymysql cannot escape sets and numpy types as plain values
            cursor.execute(insert_query, (
                client_id, str(row.antecedents), str(row.consequents),
                str(row.support), str(row.confidence), str(row.lift)))

        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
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

    select_query = "SELECT * FROM orders WHERE client_id=%s"
    cursor.execute(select_query, (client_id,))

    rows = cursor.fetchall()
    column_names = [desc[0] for desc in cursor.description]
    df_mpp = pd.DataFrame(rows, columns=column_names)

    cursor.close()

    # Calculate the total quantity sold for each product and sort them in descending order
    total_sold = df_mpp.groupby("product_id")["quantity"].sum()
    MostPopularProduct = total_sold.sort_values(ascending=False).index.tolist()

    cursor = connection.cursor()

    query = "UPDATE products SET mpp = %s WHERE client_id = %s AND product_id = %s"
    for rank, product_id in enumerate(MostPopularProduct, start=1):
        cursor.execute(query, (rank, client_id, str(product_id)))
    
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
    # note: if the training run failed we want to return False so the client can be notified.
    trained = runFPGrowthTraining(client_id, connection)
    SQLConnectionClose(connection)

    return trained

