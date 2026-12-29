import asyncio
import json
import os
from pathlib import Path
import tempfile


def main():
    with tempfile.TemporaryDirectory() as directory:
        os.environ["VERDANT_DATA_DIR"] = directory
        import storage
        from agent import mcp_check
        from retrieval import build_index, search_policies
        storage.initialize()
        info = build_index()
        assert info["documents"] >= 5 and info["chunks"] >= 5
        results = search_policies("refund for courier-confirmed lost parcel")
        assert any(p["policy_id"] == "REFUND-01" for p in results["passages"])
        mcp = asyncio.run(mcp_check("C001", "VD-1001"))
        assert "lookup_order" in mcp["tools"]
        assert "VD-1001" in json.dumps(mcp["result"])
        other = asyncio.run(mcp_check("C002", "VD-1001"))
        assert "not found" in json.dumps(other["result"])
        print(json.dumps({"status": "PASS", "index": info, "mcp": mcp}, indent=2))


if __name__ == "__main__":
    main()
