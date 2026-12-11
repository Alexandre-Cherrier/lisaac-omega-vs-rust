"""Generates the test data used by the reports (seed 42): test.csv (1M rows) and test.json (200k objects).
usage: python3 gen_data.py <output_dir>"""
import random, json, sys, os
out = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(out, exist_ok=True)
random.seed(42)
with open(os.path.join(out, 'test.csv'), 'w') as f:
    f.write('id,city,qty,price\n')
    cities = ['Paris', 'Lyon', 'Nancy', 'Lille', 'Nantes', 'Metz', 'Brest', 'Nice']
    for i in range(1_000_000):
        f.write(f"{i},{random.choice(cities)},{random.randint(1,999)},{random.uniform(0,9999):.2f}\n")
objs = [{"id": i, "name": f"user_{i}", "email": f"user{i}@example.org", "active": i % 3 == 0,
         "score": round(random.uniform(0, 100), 3), "tags": ["alpha", "beta", "gamma"][:i % 4],
         "address": {"city": random.choice(['Paris', 'Lyon', 'Nancy']), "zip": f"{random.randint(10000,99999)}"}} for i in range(200_000)]
with open(os.path.join(out, 'test.json'), 'w') as f:
    json.dump(objs, f)
