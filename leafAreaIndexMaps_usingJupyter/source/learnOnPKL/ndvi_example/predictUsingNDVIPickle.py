import pickle
import numpy as np

with open("ndvi_classifier.pkl", "rb") as f:
    model = pickle.load(f)

ndvi_value = np.array([[0.0]])

prediction = model.predict(ndvi_value)

print(prediction)