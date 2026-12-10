
import sys
from pathlib import Path

# Add app folder to Python path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import app as flask_app


def test_dashboard_loads():
    flask_app.app.config["TESTING"] = True

    client = flask_app.app.test_client()
    response = client.get("/")

    assert response.status_code == 200


def test_add_product_validation():
    flask_app.app.config["TESTING"] = True

    client = flask_app.app.test_client()

    response = client.post(
        "/add-product",
        data={
            "name": "",
            "price": "100",
            "stock": "5"
        },
        follow_redirects=True
    )

    assert response.status_code == 200
    assert b"valid name" in response.data.lower()


def test_create_order_validation():
    flask_app.app.config["TESTING"] = True

    client = flask_app.app.test_client()

    response = client.post(
        "/create-order",
        data={
            "product_id": "1",
            "quantity": "0"
        },
        follow_redirects=True
    )

    assert response.status_code == 200
    assert b"valid quantity" in response.data.lower()
