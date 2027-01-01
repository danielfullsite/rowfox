import asyncio,hashlib,importlib.util,json,sys,tempfile,unittest
from pathlib import Path
@unittest.skipUnless(importlib.util.find_spec("mcp"),"optional MCP SDK absent")
class MCPAdapter(unittest.TestCase):
    def test_official_sdk_stdio_roundtrip_and_scope(self):
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        async def check(root):
            params=StdioServerParameters(command=sys.executable,args=["-m","reportrift.mcp_server","--root",str(root)])
            async with stdio_client(params) as (read,write):
                async with ClientSession(read,write) as session:
                    await session.initialize()
                    tools=await session.list_tools()
                    self.assertEqual({t.name for t in tools.tools},{"compare_tables","compare_group_totals","check_reviewed_contract"})
                    result=await session.call_tool("compare_tables",{"source":"a.csv","candidate":"b.csv","key":"id","numeric":["amount"]})
                    r=result.structuredContent
                    self.assertEqual(r["status"],"FAIL")
                    self.assertEqual(r["findings"][0]["row"],"row-1")
                    self.assertNotIn("secret-id",json.dumps(r))
                    result=await session.call_tool("compare_tables",{"source":"../other.csv","candidate":"b.csv","key":"id"})
                    self.assertEqual(result.structuredContent["status"],"INVALID")
                    result=await session.call_tool("check_reviewed_contract",{"contract":"contract.json","approved_sha256":"0"*64})
                    self.assertEqual(result.structuredContent["status"],"INVALID")
                    result=await session.call_tool("compare_tables",{"source":".hidden.csv","candidate":"b.csv","key":"id"})
                    self.assertEqual(result.structuredContent["status"],"INVALID")
                    result=await session.call_tool("compare_group_totals",{"source":"g-source.csv","candidate":"g-candidate.csv","by":["region"],"amount":"amount","total":"total","count":"orders"})
                    self.assertEqual(result.structuredContent["status"],"FAIL")
                    self.assertEqual(result.structuredContent["findings"][0]["group"],"group-1")
                    h=hashlib.sha256((root/"contract.json").read_bytes()).hexdigest()
                    result=await session.call_tool("check_reviewed_contract",{"contract":"contract.json","approved_sha256":h})
                    self.assertEqual(result.structuredContent["status"],"FAIL")
                    self.assertTrue(result.structuredContent["contract_pin_verified"])
                    h=hashlib.sha256((root/"artifact-contract.json").read_bytes()).hexdigest()
                    result=await session.call_tool("check_reviewed_contract",{"contract":"artifact-contract.json","approved_sha256":h})
                    self.assertEqual(result.structuredContent["status"],"PASS")
                    self.assertNotIn("secret-token",json.dumps(result.structuredContent))
                    h=hashlib.sha256((root/"markdown-contract.json").read_bytes()).hexdigest()
                    result=await session.call_tool("check_reviewed_contract",{"contract":"markdown-contract.json","approved_sha256":h})
                    self.assertEqual(result.structuredContent["status"],"FAIL")
                    self.assertNotIn("secret-id",json.dumps(result.structuredContent))
                    h=hashlib.sha256((root/"hidden-contract.json").read_bytes()).hexdigest()
                    result=await session.call_tool("check_reviewed_contract",{"contract":"hidden-contract.json","approved_sha256":h})
                    self.assertEqual(result.structuredContent["status"],"INVALID")
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/"a.csv").write_text("id,amount\nsecret-id,10\n")
            (p/"b.csv").write_text("id,amount\nsecret-id,20\n")
            (p/".hidden.csv").write_text("id,amount\nX,10\n")
            (p/"g-source.csv").write_text("region,amount\nNorth,10\nSouth,20\n")
            (p/"g-candidate.csv").write_text("region,total,orders\nNorth,11,1\nSouth,19,1\n")
            h=hashlib.sha256((p/"a.csv").read_bytes()).hexdigest()
            (p/"contract.json").write_text(json.dumps({"version":1,"checks":[{"id":"r","kind":"compare","source":"a.csv","source_sha256":h,"candidate":"b.csv","key":"id","numeric":["amount"]}]}))
            (p/"converted.md").write_text("| id | amount |\n| --- | --- |\n| secret-id | 20 |")
            (p/"markdown-contract.json").write_text(json.dumps({"version":1,"checks":[{"id":"md","kind":"markdown","source":"a.csv","source_sha256":h,"candidate":"converted.md","key":"id","numeric":["amount"]}]}))
            (p/"meta.json").write_text('{"secret-token":"hello"}')
            (p/"artifact-contract.json").write_text(json.dumps({"version":1,"checks":[{"id":"meta","kind":"json","candidate":"meta.json","assertions":[{"pointer":"/secret-token","op":"equals","value":"hello"}]}]}))
            (p/"hidden-contract.json").write_text(json.dumps({"version":1,"checks":[{"id":"meta","kind":"artifact","candidate":".hidden.csv","rules":{"min_bytes":1}}]}))
            asyncio.run(check(p))
if __name__=="__main__":unittest.main()
