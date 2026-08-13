from pymongo import MongoClient
from urllib.parse import quote_plus
from utils.common import get_mongo_credentials

mongo_credentials = get_mongo_credentials()


def get_mongo_connection() -> MongoClient:
    conn_url = (
        "mongodb://{}:{}@{}:{}/{}?authSource={}&retryWrites=true&w=majority".format(
            quote_plus(mongo_credentials["db_user"]),
            quote_plus(mongo_credentials["db_pwd"]),
            mongo_credentials["db_host"],
            mongo_credentials["db_port"],
            mongo_credentials["db_schema"],
            mongo_credentials["db_schema"],
        )
    )
    return MongoClient(conn_url)


def connect_to_schema(schema = mongo_credentials["db_schema"]):
    return get_mongo_connection()[schema]
    


if __name__ == "__main__":
    db_conn: MongoClient = get_mongo_connection()
    
    print(db_conn.server_info())