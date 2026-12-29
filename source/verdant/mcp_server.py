import os
from mcp.server.fastmcp import FastMCP
import storage

storage.initialize()
server = FastMCP("Verdant Store Tools")
CUSTOMER = os.environ.get("VERDANT_CUSTOMER", "C001")


@server.tool(description="Fetch fresh courier status, amount paid and stock for the selected customer's order.")
def lookup_order(order_id: str) -> dict:
    return storage.get_order(CUSTOMER, order_id)


@server.tool(description='List orders belonging to the selected demonstration customer.')
def list_my_orders() -> list:
    return [r for r in storage.rows("orders") if r["customer"] == CUSTOMER]


@server.tool(description='Create a pending staff proposal after checking order and policy. action is investigation, staff_review, refund or replacement. source is a retrieved policy ID. This never executes payments or shipping.')
def propose_resolution(order_id: str, action: str, reason: str, source: str) -> dict:
    return storage.propose(CUSTOMER, order_id, action, reason, source)


if __name__ == "__main__":
    server.run(transport="stdio")
