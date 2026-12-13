"""Identify the V8 staging transport without importing or touching training."""

import json


def receipt():
    """Describe the isolated transport acceptance probe."""
    return {"probe": "signed-source-staging", "sequence": 1, "training": False}


if __name__ == "__main__":
    print(json.dumps(receipt(), sort_keys=True))
