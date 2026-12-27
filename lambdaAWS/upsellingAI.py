import pandas as pd
import ast
from itertools import chain
import os
from typing import Dict, List, Literal, Optional
import json
from dotenv import load_dotenv
import time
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
        Dict: Dictionary containing Status code and recommendations as a JSON string.
    """

    # note: changed because JSON keys are always strings, but association rules use integer product IDs
    shopping_cart = {int(product_id): quantity for product_id, quantity in event["shopping_cart"].items()}

    # note: the defaults in getRecommendation where unused, 
    # now they are used if the optional parameters are not provided
    optional_parameters = [
        "method",
        "number_of_recommendations",
        "minimum_percentage_of_total_price",
        "maximum_percentage_of_total_price",
        "support_weight",
        "confidence_weight",
        "lift_weight",
        "consequent_support",
        "duplicate_weight"]
    provided_parameters = {name: event[name] for name in optional_parameters if event.get(name) is not None}

    recommendations = getRecommendation(
        shopping_cart = shopping_cart,
        shopping_cart_price = event["shopping_cart_price"],
        client_id = event["client_id"],
        **provided_parameters)

    return {
        "statusCode" : 200,
        "recommendations" : json.dumps(recommendations)
    }


'''
Support Functions
-------------------------------------------------------------------------------
'''

def getSQLConnection() -> pymysql.connections.Connection:
    """
    Returns connection to SQL database 
    using environmental variables from '.env' file.

    Returns:
        pymysql.connections.Connection: The SQL database connection object.
    """
    load_dotenv()

    return pymysql.connect(
        host=os.environ.get("host"),
        user=os.environ.get("user"),
        password=os.environ.get("password"),
        database=os.environ.get("database"))


def SQLConnectionClose(connector : pymysql.connections.Connection) -> bool:
    """
    Closes the SQL database connection.

    Args:
        connector (pymysql.connections.Connection): Database connection object.

    Returns:
        bool: True if the connection is successfully closed.
    """
    connector.close()

    return True


def pricesDataframeFromDatabase(
    client_id : int, 
    connection : pymysql.connections.Connection
    ) -> pd.DataFrame:
    """
    Retrieves the prices data from the database for a given client ID.

    Args:
        client_id (int): The client ID.
        connection (pymysql.connections.Connection): Database connection object.

    Returns:
        pd.DataFrame: The prices data as a pandas DataFrame.
    """
    cursor = connection.cursor()

    # note: changed so it only selects product_id and price columns instead of all columns
    select_query = "SELECT product_id, price FROM products WHERE client_id=%s"
    cursor.execute(select_query, (client_id,))

    rows = cursor.fetchall()
    column_names = [desc[0] for desc in cursor.description]

    cursor.close()

    return pd.DataFrame(rows, columns=column_names)


def getMPP(
    client_id : int, 
    connector : pymysql.connections.Connection
    ) -> List[int]:
    """
    Retrieves the Most Popular Products for a given client ID.

    Args:
        client_id (int): The client ID.
        connector (pymysql.connections.Connection): The SQL database connection object.

    Returns:
        List[int]: The list of most popular product IDs.
    """
    cursor = connector.cursor()

    # note: changed so it only selects product_id and mpp columns instead of all columns
    # and immediately sort the DataFrame by the 'mpp' column (IS NULL values will be placed at the end of the DataFrame)
    select_query = "SELECT product_id, mpp FROM products WHERE client_id=%s ORDER BY mpp IS NULL, mpp"
    cursor.execute(select_query, (client_id,))

    rows = cursor.fetchall()
    column_names = [desc[0] for desc in cursor.description]
    df = pd.DataFrame(rows, columns=column_names)
    rules = df["product_id"].values.tolist()

    cursor.close()
    
    return rules

def filteredRecommendationsWithThreshold(
    recommendation_list : List[int],
    total_price : float,
    prices_df : pd.DataFrame,
    new_transaction : Dict[int, int],
    number_of_recommendations : int,
    minimum_percentage_of_total_price : int,
    maximum_percentage_of_total_price : int
    ) -> List[int]:
    """
    Filters the recommendation list based on specified criteria.

    Args:
        recommendation_list (List[int]): The initial list of recommendations.
        total_price (float): The total price of the shopping cart.
        prices_df (pd.DataFrame): The prices data as a pandas DataFrame.
        new_transaction (Dict[int, int]): The shopping cart as a dictionary of product IDs and quantities.
        number_of_recommendations (int): The desired number of recommendations to return.
        minimum_percentage_of_total_price (int): The minimum percentage of total price for a recommended product.
        maximum_percentage_of_total_price (int): The maximum percentage of total price for a recommended product.

    Returns:
        List[int]: The filtered list of recommendations.
    """
    
    filtered_list = []

    # note: right now if only min or max percentage is provided, the other is ignored
    for recommendation in recommendation_list:
        if recommendation not in prices_df["product_id"].unique():
            continue
        # note: use iloc[0] instead of .items() so it takes the first price it finds instead of crashing
        recommendation_price = prices_df[prices_df["product_id"] == recommendation]["price"].iloc[0]

        if (minimum_percentage_of_total_price is None or maximum_percentage_of_total_price is None) \
        and recommendation not in new_transaction.keys():
            filtered_list.append(recommendation)
        elif (minimum_percentage_of_total_price is None or maximum_percentage_of_total_price is None):
            continue

        elif (minimum_percentage_of_total_price/100 * total_price) < recommendation_price \
            < (maximum_percentage_of_total_price/100 * total_price) and recommendation not in new_transaction.keys():
            filtered_list.append(recommendation)

        if len(filtered_list) >= number_of_recommendations:
            break

    return filtered_list


def rankRecommendations(
    prediction_items : Dict[int, List[float]],
    support_weight : float,
    confidence_weight : float,
    lift_weight : float,
    consequent_support : float,
    duplicate_weight : float
    ) -> List[int]:
    """
    Ranks the FP-growth recommendations based on specified weights and criteria.

    Args:
        prediction_items (Dict[int, List[float, int]]): Dictionary of prediction items with their associated weights.
        support_weight (float): The weight for support.
        confidence_weight (float): The weight for confidence.
        lift_weight (float): The weight for lift.
        consequent_support (float): The weight for consequent support.
        duplicate_weight (float): The weight for duplicates.

    Returns:
        List[int]: The ranked list of FP-growth recommendations.
    """
    product_weights_dict = {}
    for product_id in prediction_items.keys():
        supp = support_weight * prediction_items[product_id][0]
        conf = confidence_weight * prediction_items[product_id][1]
        lift = lift_weight * prediction_items[product_id][2]
        consequent_supp = consequent_support * (prediction_items[product_id][3] / sum(
            [prediction_items[x][3] for x in prediction_items.keys()]))

        duplicate_threshold = duplicate_weight * prediction_items[product_id][4]

        product_weights_dict[product_id] = supp + conf + lift + consequent_supp + duplicate_threshold

    return sorted(product_weights_dict, key=product_weights_dict.get, reverse=True)


def compare(
    list_1 : List[float], 
    list_2 : List[float]
    ) -> bool:
    """
    Compares two lists and checks if the second list has two or more 
    parameter values larger than the values in the first list.

    Args:
        list_1 (List[float]): The first list for comparison.
        list_2 (List[float]): The second list for comparison.

    Returns:
        bool: True if list_2 has two or more values larger than list_1, False otherwise.
    """

    return len([i for i, j in zip(list_1, list_2) if j > i]) >= 2


def featureWeight(
    antecedent : set[int], 
    new_transaction : Dict[int, int]
    ) -> int:
    """
    Returns the weight of a feature in a transaction based on its frequency.

    Args:
        antecedent (set[int]): The antecedent features.
        new_transaction (Dict[int, int]): The shopping cart as a dictionary of product IDs and quantities.

    Returns:
        int: The weight of the feature.
    """

    return min([new_transaction[feature] for feature in antecedent])


def SetConv(txt) -> set:
    """
    Converts a string representation of a set to a set object.

    Args:
        txt (str): The string representation of a set.

    Returns:
        set: The set object.
    """

    return set() if txt == 'set()' else ast.literal_eval(txt)


def associationRulesFromDatabase(
    client_id : int, 
    connection : pymysql.connections.Connection
    ) -> pd.DataFrame:
    """
    Retrieves the association rules data from the database for a given client ID.

    Args:
        client_id (int): The client ID.
        connection (pymysql.connections.Connection): The database connection object.

    Returns:
        pd.DataFrame: The association rules data as a pandas DataFrame.
    """
    cursor = connection.cursor()

    select_query = "SELECT * FROM association_rules WHERE client_id=%s"
    cursor.execute(select_query, (client_id,))

    rows = cursor.fetchall()
    column_names = [desc[0] for desc in cursor.description]
    rules = pd.DataFrame(rows, columns=column_names)

    cursor.close()

    rules["antecedents"] = rules["antecedents"].apply(SetConv)
    rules["consequents"] = rules["consequents"].apply(SetConv)

    return rules


'''
Prediction Algorithm:
-------------------------------------------------------------------------------
'''

def predictItem(
    connector,
    restaurant_id,
    new_transaction,
    total_price,
    prices_df,
    rules_df,
    method,
    number_of_recommendations,
    minimum_percentage_of_total_price,
    maximum_percentage_of_total_price,
    support_weight,
    confidence_weight,
    lift_weight,
    consequent_support,
    duplicate_weight
) -> List[int]:  
    """
    Predicts items to recommend based on the given parameters.

    Args:
        connector (pymysql.connections.Connection): The database connection object.
        restaurant_id (int): The restaurant ID.
        new_transaction (Dict[int, int]): The shopping cart as a dictionary of product IDs and quantities.
        total_price (float): The total price of the shopping cart.
        prices_df (pd.DataFrame): The prices data as a pandas DataFrame.
        rules_df (pd.DataFrame): The association rules data as a pandas DataFrame.
        method (str): The prediction method to use ("mixed", "confidence", "support", "lift").
        number_of_recommendations (int): The desired number of recommendations to return.
        minimum_percentage_of_total_price (int): The minimum percentage of total price for a recommended product.
        maximum_percentage_of_total_price (int): The maximum percentage of total price for a recommended product.
        support_weight (float): The weight for support.
        confidence_weight (float): The weight for confidence.
        lift_weight (float): The weight for lift.
        consequent_support (float): The weight for consequent support.
        duplicate_weight (float): The weight for duplicates.

    Returns:
        List[int]: The filtered list of recommended item IDs.
    """
    # note: moved ValueError check to the top of the function to avoid unnecessary computations,
    # and avoid code fall through if two rules recommend the same product and the second doesn't score higher
    if method not in ["mixed", "confidence", "support", "lift"]:
        raise ValueError("Invalid option. Please choose from: ""\'confidence\', \'support\', \'lift' or 'mixed' ")
    
    prediction_items = {}

    for _, rule in rules_df.iterrows():
        antecedent = rule["antecedents"]
        consequents = rule["consequents"]

        # Ensure that the cart does not contain non-purchased items
        dictionaryNoNan = dict((k, v) for k, v in new_transaction.items() if v > 0)
        # Check if the antecedent is a subset of the keys in the new transaction and 
        # that the consequents are not already in the new transaction
        if not set(antecedent).issubset(dictionaryNoNan.keys()) or set(consequents).issubset(dictionaryNoNan.keys()):
            continue

        support = rule["support"]
        confidence = rule["confidence"]
        lift = rule["lift"]

        for consequent in consequents:
            if method == "mixed":
                if consequent not in prediction_items.keys():
                    prediction_items[consequent] = [support, confidence, lift, 1, 
                                                    featureWeight(antecedent, new_transaction)]
                else:
                    prediction_items[consequent][3] += 1
                    if compare(prediction_items[consequent],[support, confidence, lift]):
                        prediction_items[consequent][0] = support
                        prediction_items[consequent][1] = confidence
                        prediction_items[consequent][2] = lift
                        prediction_items[consequent][4] = featureWeight(antecedent, new_transaction)

            elif method == "confidence" and (
                consequent not in prediction_items.keys()
                or prediction_items[consequent] < confidence
            ):
                prediction_items[consequent] = confidence

            elif method == "lift" and (
                consequent not in prediction_items.keys()
                or prediction_items[consequent] < lift
            ):
                prediction_items[consequent] = lift

            elif method == "support" and (
                consequent not in prediction_items.keys()
                or prediction_items[consequent] < support
            ):
                prediction_items[consequent] = support

    # If there are no predictions, use most popular consequents from the rules_df, 
    # otherwise rank the predictions based on the specified method
    if not prediction_items:
        recommendation_list = list(
            chain(chain.from_iterable(rules_df["consequents"].value_counts().keys()))
            )
        recommendation_list = list(dict.fromkeys(recommendation_list))

    elif method == "mixed" and prediction_items:
        recommendation_list = rankRecommendations(
            prediction_items=prediction_items, 
            support_weight=support_weight, 
            confidence_weight=confidence_weight, 
            lift_weight=lift_weight, 
            consequent_support=consequent_support, 
            duplicate_weight=duplicate_weight)

    else:
        # note: added reverse=True because we want the highest values first
        recommendation_list = sorted(prediction_items, key=prediction_items.get, reverse=True)

    # suplement the recommendation list with the MPP and MFC if they are not already included
    for mfc in list(chain(chain.from_iterable(rules_df["consequents"].value_counts().keys()))):
        if mfc not in recommendation_list:
            recommendation_list.append(mfc)

    for mpp in getMPP(restaurant_id, connector):
        if mpp not in recommendation_list:
            recommendation_list.append(mpp)

    return_list = filteredRecommendationsWithThreshold(
            recommendation_list=recommendation_list, 
            total_price=total_price,
            prices_df=prices_df,
            new_transaction=new_transaction,
            number_of_recommendations=number_of_recommendations,
            minimum_percentage_of_total_price=minimum_percentage_of_total_price,
            maximum_percentage_of_total_price=maximum_percentage_of_total_price
            )
    
    return return_list


'''
Run Algorithm:
-------------------------------------------------------------------------------
'''

def getRecommendation(
    shopping_cart : Dict[int, int],
    shopping_cart_price : float,
    client_id : int,
    method : Literal["mixed", "confidence", "support", "lift"] = "mixed",
    number_of_recommendations : int = 10,
    minimum_percentage_of_total_price : Optional[float] = None,
    maximum_percentage_of_total_price : Optional[float] = None,
    support_weight : float = 1.0,
    confidence_weight : float = 1.0,
    lift_weight : float = 1.0,
    consequent_support : float = 1.0,
    duplicate_weight : float = 1.0
    ) -> List[int]:
    """
    Retrieves recommendations based on the given parameters.

    Args:
        shopping_cart (Dict[int, int]): The shopping cart as a dictionary of product IDs and quantities.
        shopping_cart_price (float): The total price of the shopping cart.
        client_id (int): The client ID.
        method (Literal["mixed", "confidence", "support", "lift"], optional): The prediction method to use. Defaults to "mixed".
        number_of_recommendations (int, optional): The desired number of recommendations to return. Defaults to 10.
        minimum_percentage_of_total_price (Optional[float], optional): The minimum percentage of total price for a recommended product. Defaults to None.
        maximum_percentage_of_total_price (Optional[float], optional): The maximum percentage of total price for a recommended product. Defaults to None.
        support_weight (float, optional): The weight for support. Defaults to 1.0.
        confidence_weight (float, optional): The weight for confidence. Defaults to 1.0.
        lift_weight (float, optional): The weight for lift. Defaults to 1.0.
        consequent_support (float, optional): The weight for consequent support. Defaults to 1.0.
        duplicate_weight (float, optional): The weight for duplicates. Defaults to 1.0.

    Returns:
        List[int]: The list of recommended item IDs.
    """
    connector = getSQLConnection()
    rules_df = associationRulesFromDatabase(client_id, connector)
    prices_df = pricesDataframeFromDatabase(client_id, connector)
    predictions = predictItem(
        connector = connector,
        restaurant_id=client_id,
        new_transaction=shopping_cart,
        total_price=shopping_cart_price,
        prices_df=prices_df,
        rules_df=rules_df,
        method=method,
        number_of_recommendations=number_of_recommendations,
        minimum_percentage_of_total_price=minimum_percentage_of_total_price,
        maximum_percentage_of_total_price=maximum_percentage_of_total_price,
        support_weight=support_weight,
        confidence_weight=confidence_weight,
        lift_weight=lift_weight,
        consequent_support=consequent_support,
        duplicate_weight=duplicate_weight)
    SQLConnectionClose(connector)

    return predictions


'''
Algorithm Testing:
-------------------------------------------------------------------------------
'''

def testing() -> float:
    """
    Test and time the getRecommendation function with set parameters and print the results.

    Returns:
        float: The total execution time of the function in seconds.
    """
    shopping_cart = {934: 1, 940: 2, 909: 1}

    st = time.time()

    recommendations_getRecommendations_func = getRecommendation(
        shopping_cart = shopping_cart,
        shopping_cart_price = 10,
        client_id = 102,
        method = "mixed",
        number_of_recommendations = 10,
        minimum_percentage_of_total_price = None,
        maximum_percentage_of_total_price = None,
        support_weight = 1.0,
        confidence_weight = 1.0,
        lift_weight = 1.0,
        consequent_support = 1.0,
        duplicate_weight = 1.0)

    print("recommendations getRecommendation func: ", recommendations_getRecommendations_func)

    et = time.time()

    print("cart: ", shopping_cart)
    running_time = et - st
    print("total execution time: ", running_time)

    return running_time



def averageRunningTime(iterations = 100) -> float:
    """
    Calculate the average running time of the getRecommendation function.

    Args:
        iterations (int): The number of iterations to run the testing function. Defaults to 100.

    Returns:
        float: The average running time in seconds.
    """
    total_time = 0
    for _ in range(iterations):
        total_time += testing()

    return total_time / iterations

if __name__ == "__main__":
    testing()
    # print("average execution time: ", averageRunningTime())

