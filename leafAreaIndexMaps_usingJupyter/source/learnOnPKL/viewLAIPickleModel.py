import pickle
from pprint import pprint
# Load model
with open("../sl2p_nets/s2_20m_sl2pccrs.pkl", "rb") as f:
    model = pickle.load(f)
#print(model)

print(type(model))

if isinstance(model, dict):
    print("\nKeys:")
    for k in model.keys():
        print(k)

print("type =", model["type"])
print("columns type =", type(model["columns"]))
print("features type =", type(model["features"]))

if hasattr(model["columns"], "__len__"):
    print("columns len =", len(model["columns"]))

if hasattr(model["features"], "__len__"):
    print("features len =", len(model["features"]))

#print(model["columns"])

first = model["features"][0]

print(first.keys())


pprint(first)

props = model["features"][0]["properties"]

for i in range(1, 104):
    key = f"tabledata{i}"
    print(f"{i:3d}: {props[key]}")

import numpy as np

props = model["features"][0]["properties"]

# ---- Hidden layer weights ----
w1 = np.array(
    [props[f"tabledata{i}"] for i in range(31, 86)]
).reshape(5, 11)

# ---- Hidden layer biases ----
b1 = np.array(
    [props[f"tabledata{i}"] for i in range(87, 92)]
)

# ---- Output weights ----
w2 = np.array(
    [props[f"tabledata{i}"] for i in range(93, 98)]
)

# ---- Output bias ----
b2 = props["tabledata99"]

print("W1 shape:", w1.shape)
print("b1 shape:", b1.shape)
print("W2 shape:", w2.shape)
print("b2:", b2)

#Test with a dummy value:
x = np.zeros(11)

hidden = 2/(1+np.exp(-2*(w1 @ x + b1))) - 1

y = np.dot(w2, hidden) + b2

print(y)