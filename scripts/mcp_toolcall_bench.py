#!/usr/bin/env python3
"""Paired eager/deferred evaluation through Studio's production MCP dispatcher."""
from __future__ import annotations
import argparse
import mcp_toolcall_bench_report as result

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub=parser.add_subparsers(dest="command",required=True)
    check=sub.add_parser("check",help="validate fixture catalogs without model calls")
    check.add_argument("--cases",nargs="+")
    check.set_defaults(fn=result.check)
    run=sub.add_parser("run",help="paired eager/deferred model evaluation")
    run.add_argument("--endpoint",required=True,help="OpenAI-compatible URL@model")
    run.add_argument("--out",required=True)
    run.add_argument("--cases",nargs="+")
    run.add_argument("--case",nargs="+")
    run.add_argument("--runs",type=int,default=0)
    run.add_argument("--max-turns",type=int,default=0)
    run.add_argument("--mode",choices=("both","eager","deferred"),default="both")
    run.add_argument("--temperature",type=float,default=0.6)
    run.add_argument("--max-tokens",type=int,default=1024)
    run.add_argument("--seed",type=int)
    run.add_argument("--timeout",type=float,default=300.0)
    run.add_argument("--retries",type=int,default=1)
    run.add_argument("--api-key-env",default="OC_API_KEY")
    run.add_argument("--model-id",default="")
    run.add_argument("--checkpoint",default="",help="checkpoint identifier or immutable hash")
    run.add_argument("--tokenizer",default="",help="tokenizer identifier/revision or immutable hash")
    run.add_argument("--quantization",default="")
    run.add_argument("--backend",default="")
    run.set_defaults(fn=result.run)
    args=parser.parse_args(argv)
    return args.fn(args)

if __name__=="__main__":
    raise SystemExit(main())
