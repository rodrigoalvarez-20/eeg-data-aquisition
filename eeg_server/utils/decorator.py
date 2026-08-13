from functools import wraps
import sys

# Custom imports
from utils.mongo import connect_to_schema


def service_decorator(mongo_alias=None, mongo_connection=False):
    """
    Decorator function to create the logger and MongoDB connection
    Args:
        - mongo_alias: If used, needs to specify the collection to connect
        - mongo_connection: Boolean value indicating to return the general MongoDB connection
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                if mongo_alias is not None:
                    mongo_con = connect_to_schema()
                    kwargs["db"] = (
                        mongo_con[mongo_alias] if not mongo_connection else mongo_con
                    )
            except Exception as ex:
                print(ex)
                sys.exit(-1)
            return func(*args, **kwargs)

        return wrapper

    return decorator
