import pickle

# Load model
with open("ndvi_classifier.pkl", "rb") as f:
    model = pickle.load(f)
print(model)

print("Input features:", model.n_features_in_)
print("Output classes:", model.classes_)
print("Iterations:", model.n_iter_)
print("Loss:", model.loss_)
print("Layers:", model.n_layers_)
print("Outputs:", model.n_outputs_)
print("Layer sizes:", model.hidden_layer_sizes)

for i, w in enumerate(model.coefs_):
    print(f"\nLayer {i} weights:")
    print("Shape:", w.shape)
    print(w)
for i, b in enumerate(model.intercepts_):
    print(f"\nLayer {i} biases:")
    print(b)
"""
for key, value in model.__dict__.items():
    print(key, type(value))
"""