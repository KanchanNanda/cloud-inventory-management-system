
import os
import boto3
import pymysql
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()


@lru_cache(maxsize=1)
def get_db_password():
    local_password = os.getenv("DB_PASSWORD")

    if local_password:
        return local_password

    ssm = boto3.client("ssm", region_name="ap-southeast-2")

    response = ssm.get_parameter(
        Name="/cloud-inventory/prod/DB_PASSWORD",
        WithDecryption=True
    )

    return response["Parameter"]["Value"]


def get_db_connection():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER"),
        password=get_db_password(),
        database=os.getenv("DB_NAME"),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False
    )
