import csv,sys
s=0.0;n=0
with open(sys.argv[1],newline='') as f:
    r=csv.reader(f); next(r)
    for row in r: s+=float(row[3]); n+=1
print(n,s)
