from unittest.mock import patch
from main import check_order_status, lookup_customer


def test_lookup_customer_found_mocked():
    mock_crm = {
        "CUST-555": {"name": "Ananya Verma", "tier": "Silver", "email": "ananya@example.com", "wallet_balance": 120}
    }
    with patch.dict("main.CRM_DB", mock_crm, clear=True):
        result = lookup_customer("cust-555")
        assert result["found"] is True
        assert result["name"] == "Ananya Verma"
        assert result["tier"] == "Silver"
        assert result["wallet_balance"] == 120


def test_lookup_customer_not_found_mocked():
    with patch.dict("main.CRM_DB", {}, clear=True):
        result = lookup_customer("CUST-999")
        assert result["found"] is False
        assert "not found" in result["error"].lower()


def test_check_order_status_found_mocked():
    mock_orders = {
        "ORD-7777": {"customer_id": "CUST-555", "status": "Shipped", "eta": "Tomorrow", "item": "Mechanical Mouse"}
    }
    with patch.dict("main.ORDERS_DB", mock_orders, clear=True):
        result = check_order_status("ord-7777")
        assert result["found"] is True
        assert result["status"] == "Shipped"
        assert result["item"] == "Mechanical Mouse"


def test_check_order_status_not_found_mocked():
    with patch.dict("main.ORDERS_DB", {}, clear=True):
        result = check_order_status("ORD-0000")
        assert result["found"] is False
        assert "not found" in result["error"].lower()
