#!/usr/bin/env python3
"""Local Rowfox stdio client; use only approved files and a dedicated root."""
import argparse
import asyncio
import json
import sys
from datetime import timedelta
from pathlib import Path
from importlib.metadata import version

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

CODES = {'PASS': 0, 'FAIL': 1, 'INVALID': 2}

async def compare(root, source, candidate, key, numeric):
    if version('rowfox') != '0.7.8':
        raise RuntimeError('This pilot is pinned to Rowfox 0.7.8.')
    root = Path(root).resolve(strict=True)
    if not root.is_dir() or root in (Path(root.anchor), Path.home().resolve()):
        raise ValueError('Use a dedicated authorized project directory.')
    params = StdioServerParameters(command=sys.executable, args=['-m','rowfox','mcp','--root',str(root)])
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=60)) as session:
            await session.initialize()
            tools = await session.list_tools()
            tool = next((t for t in tools.tools if t.name == 'compare_tables'), None)
            if tool is None or tool.annotations is None or tool.annotations.readOnlyHint is not True:
                raise RuntimeError('Expected read-only comparison tool is unavailable.')
            result = await session.call_tool('compare_tables', {'source':source,'candidate':candidate,'key':key,'numeric':numeric})
            if result.isError or not isinstance(result.structuredContent,dict):
                raise RuntimeError('MCP did not return a structured comparison.')
            data = result.structuredContent
            # Do not output records, findings, or identifying cell values.
            status = data.get('status')
            if status not in CODES:
                raise RuntimeError('Comparison did not produce a recognized status.')
            return {'status':status,'rowfox_version':version('rowfox'),'tool':'compare_tables'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',required=True)
    p.add_argument('--source',required=True,help='Independently approved reference, relative to root')
    p.add_argument('--candidate',required=True,help='Exported deliverable, relative to root')
    p.add_argument('--key',action='append',required=True)
    p.add_argument('--numeric',action='append',default=[])
    a=p.parse_args()
    try:
        data=asyncio.run(compare(a.root,a.source,a.candidate,a.key,a.numeric))
    except Exception:
        print(json.dumps({'status':'UNAVAILABLE','message':'Comparison could not finish. Do not accept the export.'}))
        return 3
    print(json.dumps(data))
    return CODES[data['status']]

if __name__=='__main__':
    raise SystemExit(main())
