import pickle
import numpy as np

# ---------- Load model ----------
with open("../sl2p_nets/s2_20m_sl2pccrs.pkl", "rb") as f:
    model = pickle.load(f)

# Select one network (first feature)
props = model["features"][0]["properties"]

# ---------- Extract NN weights ----------
w1 = np.array(
    [props[f"tabledata{i}"] for i in range(31, 86)]
).reshape(5, 11)

b1 = np.array(
    [props[f"tabledata{i}"] for i in range(87, 92)]
)

w2 = np.array(
    [props[f"tabledata{i}"] for i in range(93, 98)]
)

b2 = props["tabledata99"]

# ---------- Activation function ----------
def tansig(x):
    return 2 / (1 + np.exp(-2 * x)) - 1


# ---------- Example inputs ----------
# B3,B4,B5,B6,B7,B8A,B11,B12,cos(SZA),cos(VZA),cos(RAA)

x = np.array([
    0.08,   # B3
    0.06,   # B4
    0.12,   # B5
    0.20,   # B6
    0.25,   # B7
    0.30,   # B8A
    0.18,   # B11
    0.10,   # B12
    0.90,   # cos(SZA)
    0.99,   # cos(VZA)
    0.80    # cos(RAA)
])

# ---------- Forward pass ----------
hidden = tansig(w1 @ x + b1)
print("Weights w1: ", w1)
print("Bias b1: ", b1)
print ("Hidden layer: ", hidden)
print("Weights w2: ", w2)
print("Bias b2: ", b2)
prediction = np.dot(w2, hidden) + b2

print("Prediction =", prediction)