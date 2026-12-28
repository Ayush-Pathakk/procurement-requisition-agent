"""MCP stdio server: read-only, parameterized procurement tools."""
from mcp.server.fastmcp import FastMCP
from app import core
mcp = FastMCP("procurement", log_level="WARNING")

def _rows(sql, *a):
    with core.db() as c: return [dict(r) for r in c.execute(sql, a)]

def _one(sql, *a):
    r = _rows(sql, *a)
    if not r: raise ValueError("Record not found")
    return r[0]

@mcp.tool()
def search_products(kind: str) -> dict:
    """Offers for a product type, cheapest first."""
    return {"products": _rows("SELECT * FROM products WHERE kind=? ORDER BY price", kind.lower().strip())}
@mcp.tool()
def get_supplier_details(supplier_id: int) -> dict:
    """Supplier record."""
    return _one("SELECT * FROM suppliers WHERE id=?", supplier_id)
@mcp.tool()
def check_supplier_eligibility(supplier_id: int) -> dict:
    """Whether a supplier may be used."""
    r = _one("SELECT eligible,reason FROM suppliers WHERE id=?", supplier_id)
    return {"eligible": bool(r["eligible"]), "reason": r["reason"]}
@mcp.tool()
def check_department_budget(department: str) -> dict:
    """Available budget in paise."""
    return _one("SELECT department,available FROM budgets WHERE department=?", department.lower())
@mcp.tool()
def get_procurement_policy() -> dict:
    """Policy values."""
    return core.policy()
@mcp.tool()
def calculate_requisition_total(product_id: int, quantity: int) -> dict:
    """Exact total in paise."""
    if not 0 < quantity <= 10000: raise ValueError("quantity must be 1..10000")
    p = _one("SELECT price FROM products WHERE id=?", product_id)["price"]
    return {"unit_price": p, "total": p * quantity}
@mcp.tool()
def get_approval_requirements(total: int, category: str) -> dict:
    """Required approver role."""
    return {"role": core.approval_role(total, category)}

if __name__ == "__main__":
    mcp.run("stdio")
