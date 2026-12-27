# Recommender system for cashiers

This repository currently contains the results of a 4 week project for the company FoodTicket. The goal of the project is to increase cross-selling by generating good recommendations.

## Usage 

Required python libraries:

(note: removed unnecessary imports)
- pandas
- numpy
- mlxtend
- dotenv
- pymysql

# Documentation

## 2 main python files

- upsellingAI.py <br />
Used to recommend items using pre-made association rules, and an order basket as input.
Takes in further parameters specified below.  

- upsellingTraining.py<br />
Used to generate assocation rules for a given client of FoodTicket, using the order data gathered by FoodTicket.

## Implementation and parameter details

### upsellingAI.py

#### Function rundown in upselling.py
- def lambda_handler():
    """<br />

    Lambda function handler.

    Args:<br />

        event (Dict): The event data passed to the Lambda function. (contents are specified in parameter rundown)
        context (object): The context object passed to the Lambda function.

    Returns:<br />

        Dict: Dictionary containing Status code and recommendations as a JSON string.
    """
- def getSQLConnection() -> pymysql.connections.Connection:
    """<br />
    
    Returns connection to SQL database 
    using environmental variables from '.env' file.

    Returns:<br />

        pymysql.connections.Connection: The SQL database connection object.
    """
- def SQLConnectionClose():
    """<br />
    Closes the SQL database connection.

    Args:<br />

        connector (pymysql.connections.Connection): Database connection object.

    Returns:<br />

        bool: True if the connection is successfully closed.
    """
- def pricesDataframeFromDatabase():
    """<br />
    Retrieves the prices data from the database for a given client ID.

    Args:<br />

        client_id (int): The client ID.
        connection (pymysql.connections.Connection): Database connection object.

    Returns:<br />

        pd.DataFrame: The prices data as a pandas DataFrame.
    """
- def getMPP():
    """<br />
    Retrieves the Most Popular Products for a given client ID.

    Args:<br />

        client_id (int): The client ID.
        connector (pymysql.connections.Connection): The SQL database connection object.

    Returns:<br />

        List[int]: The list of most popular product IDs.
    """
- def filteredRecommendationsWithThreshold():
    """<br />
    Filters the recommendation list based on specified criteria.

    Args:<br />

        recommendation_list (List[int]): The initial list of recommendations.
        total_price (float): The total price of the shopping cart.
        prices_df (pd.DataFrame): The prices data as a pandas DataFrame.
        new_transaction (Dict[int, int]): The shopping cart as a dictionary of product IDs and quantities.
        number_of_recommendations (int): The desired number of recommendations to return.
        minimum_percentage_of_total_price (int): The minimum percentage of total price for a recommended product.
        maximum_percentage_of_total_price (int): The maximum percentage of total price for a recommended product.

    Returns:<br />

        List[int]: The filtered list of recommendations.
    """
- def rankRecommendations():
    """<br />
    Ranks the FP-growth recommendations based on specified weights and criteria.

    Args:<br />

        prediction_items (Dict[int, List[float, int]]): Dictionary of prediction items with their associated weights.
        support_weight (float): The weight for support.
        confidence_weight (float): The weight for confidence.
        lift_weight (float): The weight for lift.
        consequent_support (float): The weight for consequent support.
        duplicate_weight (float): The weight for duplicates.

    Returns:<br />

        List[int]: The ranked list of FP-growth recommendations.
    """
- def compare():
    """<br />
    Compares two lists and checks if the second list has two or more 
    parameter values larger than the values in the first list.

    Args:<br />

        list_1 (List[float]): The first list for comparison.
        list_2 (List[float]): The second list for comparison.

    Returns:<br />

        bool: True if list_2 has two or more values larger than list_1, False otherwise.
    """
- def featureWeight():
    """<br />
    Returns the weight of a feature in a transaction based on its frequency.

    Args:<br />

        antecedent (int): The antecedent feature.
        new_transaction (Dict[int, int]): The shopping cart as a dictionary of product IDs and quantities.

    Returns:<br />

        int: The weight of the feature.
    """
- def SetConv():
    """<br />
    Converts a string representation of a set to a set object.

    Args:<br />

        txt (str): The string representation of a set.

    Returns:<br />

        set: The set object.
    """
- def associationRulesFromDatabase():
    """<br />
    Retrieves the association rules data from the database for a given client ID.

    Args:<br />

        client_id (int): The client ID.
        connection (pymysql.connections.Connection): The database connection object.

    Returns:<br />

        pd.DataFrame: The association rules data as a pandas DataFrame.
    """
- def predictItem():  
    """<br />
    Predicts items to recommend based on the given parameters.

    Args:<br />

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

    Returns:<br />
    
        List[int]: The filtered list of recommended item IDs.
    """
- def getRecommendation():
    """<br />
    Retrieves recommendations based on the given parameters.

    Args:<br />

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
        duplicate_weight (int, optional): The weight for duplicates. Defaults to 1.0.

    Returns:<br />

        List[int]: The list of recommended item IDs.
    """
- def testing():
    """<br />
    Test and time the getRecommendation function with set parameters and print the results.

    Returns:<br />

        float: The total execution time of the function in seconds.
    """
- def averageRunningTime():
    """<br />
    Calculate the average running time of the getRecommendation function.

    Args:<br />

        iterations (int): The number of iterations to run the testing function. Defaults to 100.

    Returns:<br />

        float: The average running time in seconds.
    """

#### Parameter rundown in upselling.py

&nbsp;&nbsp;&nbsp;&nbsp;The event data passed to the lambda function: <br />

- "shopping_cart"<br />
&nbsp;&nbsp;&nbsp;&nbsp;List of all products in a new order
- "shopping_cart_price"<br />
&nbsp;&nbsp;&nbsp;&nbsp;The total price of the new order
- "client_id"<br />
&nbsp;&nbsp;&nbsp;&nbsp;This id marks the specific client where the order is made at
- "method", (Literal/Class), (standard = "mixed")<br />
&nbsp;&nbsp;&nbsp;&nbsp;The prediction method to use, current options are ("mixed", "confidence", "support", "lift")<br />
The "mixed" method is very tunable, as one can adjust how heavy different assocation rule features weight in the recommendation. The rest are simpler methods based on individual statistics, i.e. "confidence" decides entirely based on the confidence of the rules. The same goes for "support" and "lift".
- "number_of_recommendations", (int), (standard = 10)<br />
&nbsp;&nbsp;&nbsp;&nbsp;The desired number of recommendations to return.
- "minimum_percentage_of_total_price", (float), (Optional), (standard = None) <br />
&nbsp;&nbsp;&nbsp;&nbsp;The minimum percentage of total price for a recommended product.
- "maximum_percentage_of_total_price", (float), (Optional), (standard = None) <br />
&nbsp;&nbsp;&nbsp;&nbsp;The maximum percentage of total price for a recommended product. This maximum and minimum can be adjusted to focus more on recommending relatively cheap or expensive items. Seeing as they are percentages of the total price, the price of the recommended product also depends on the amount the customer is already paying.
#### The following parameters are only relevent in the case where the method is "mixed", the mixed method is thus very tunable, while the other methods are quite fixed.
- "support_weight", (float), (standard = 1.0) <br />
&nbsp;&nbsp;&nbsp;&nbsp;The weight for support<br />
Support indicates how frequently two itemsets appear in the same order in the data. So increasing the support weight causes the support to play more of a role in the decision of the recommendation. A more technical definition is in the technical report. <br />
- "confidence_weight", (float), (standard = 1.0) <br />
&nbsp;&nbsp;&nbsp;&nbsp;The weight for confidence <br />
Confidence measures the likelihood that itemset $B$ will appear in an order given that itemset $A$ appears. Confidence can also be seen as an estimate of the conditional probability $P(B|A)$. So increasing the confidence weight causes the confidence to play more of a role in the decision of the recommendation. A more technical definition is in the technical report.
<br />
- "lift_weight", (float), (standard = 1.0) <br />
&nbsp;&nbsp;&nbsp;&nbsp;The weight for lift.<br />
The lift of a rule is the ratio of the observed support of the rule to that expected if the antecedent and consequent were independent. So increasing the lift weight causes the lift to play more of a role in the decision of the recommendation. A more technical definition is in the technical report. <br />
- "consequent_support", (float), (standard = 1.0) <br />
&nbsp;&nbsp;&nbsp;&nbsp;The weight for consequent support, i.e. A high consequent support adds more weight to items that commonly appear as consequents.
- "duplicate_weight", (float), (standard = 1.0) <br />
&nbsp;&nbsp;&nbsp;&nbsp;The weight for duplicates.


### upsellingTraining.py

#### Function rundown in upsellingTraining.py

- def lambda_handler():
    """<br />
    Lambda function handler.

    Args:<br />

        event (Dict): The event data passed to the Lambda function. (contents are specified in parameter rundown)
        context (object): The context object passed to the Lambda function.

    Returns:<br />

        Dict: A dictionary containing the status code and if training succeeded.
    """
- def SQLConnectionClose():
    """<br />
    Close the SQL database connection.

    Args:<br />

        connector (pymysql.connections.Connection): The connection object to be closed.

    Returns:<br />

        bool: True if the connection is closed successfully, False otherwise.
    """
- def runFPGrowthTraining(): 
    """<br />
    Run FPGrowth training to generate association rules.

    Args:<br />

        client_id (int): The client ID for which the training is performed.
        connection (pymysql.connections.Connection): The connection object to the SQL database.

    Returns:<br />

        bool: True if the training is successful, False otherwise.
    """
- def runMPPTraining():
    """<br />
    Run Most Popular Product (MPP) training.

    Args:<br />

        client_id (int): The client ID for which the training is performed.
        connection (pymysql.connections.Connection): The connection object to the SQL database.

    Returns:<br />

        bool: True if the training is successful, False otherwise.
    """
- def runTraining():
    """<br />
    Run the complete training process.

    Args:<br />

        client_id (int): The client ID for which the training is performed.

    Returns:<br />

        bool: True if the training is successful.
    """


#### Parameter rundown in upsellingTraining.py

&nbsp;&nbsp;&nbsp;&nbsp;The event data passed to the lambda function:
- "client_id"<br />
&nbsp;&nbsp;&nbsp;&nbsp;This id marks the specific client for which the association rules should be generated. The rest of the data needed for this is obtained from the database using &nbsp;&nbsp;&nbsp;&nbsp;the client id.

## Possible future contributions

### In-Field testing
Adjustments can be made to the model and tested in the field for particular restaurants, for example, testing different methods or parameters. Through order data it can be derived what models sold more products through recommendations.

### Storage management
The algorithm can return any number of recommendations. A client could themselves provide a list of items to be prioritized. By taking the item that appears higher in both lists, one could balance revenue and storage management.

## Acknowledgements

### - Max Kowalchuk

### - Rhijn Wiegman

### - Thomas Vos
#### If anything is missing/unclear, or you have more specific questions, you can contact the contributor Thomas via this email: thomasvos2112@gmail.com.
#### He would be happy to alleviate confusion and offer assistance.

### - Quinten van Engelen

### - Rick Verplanke

