import json,sys
with open(sys.argv[1]) as f: d=json.load(f)
print(len(d))
