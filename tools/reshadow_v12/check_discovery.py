"""Verify native menu binding through the real binary writer with no game."""
import argparse
from pathlib import Path
import subprocess

from tools.reshadow_v10.client import _OPT_ROW_STRUCT, OPTION_FIELDS
from .operators import is_assist


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dll",type=Path,required=True)
    args=p.parse_args()
    raw=subprocess.check_output(["dotnet",str(args.dll.resolve(strict=True)),
                                 "--v10-v12-coverage-contract"])
    if len(raw)!=2*_OPT_ROW_STRUCT.size:
        raise ValueError("Unexpected contract bytes")
    for target,values in zip((2,4),_OPT_ROW_STRUCT.iter_unpack(raw),strict=True):
        option=dict(zip(OPTION_FIELDS,values[:11],strict=True),extra=values[11:])
        if not is_assist({"options":[option]}) or option["native_index"]!=target:
            raise ValueError("Invalid assisted option")
    print("PASS. Two fabricated native menus, main slot 2 and prompt slot 4. No games.")


if __name__=="__main__":
    main()
