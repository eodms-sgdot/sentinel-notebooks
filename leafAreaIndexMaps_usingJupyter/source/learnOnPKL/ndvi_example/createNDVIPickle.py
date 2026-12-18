import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject
from sklearn.neural_network import MLPClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
import pickle

MAX_TRAINING_SAMPLES = 100_000

# --------------------------------------------------
# Read Sentinel-2 Red and NIR bands
# --------------------------------------------------

red_file = r"C:\NRCanWorkData\EODMS_CCRS\EODMS_LAI_S2_Res\eodms_vegindices\Result_Images\Input_COG_Images\Ottawa_Sep_24_29_2026\S2B_MSIL2A_20260924T155909_N0513_R097_T18TVR_20260924T200659/T18TVR_20260924T155909_B04_20m_cog.tif"   # Red
nir_file = r"C:\NRCanWorkData\EODMS_CCRS\EODMS_LAI_S2_Res\eodms_vegindices\Result_Images\Input_COG_Images\Ottawa_Sep_24_29_2026\S2B_MSIL2A_20260924T155909_N0513_R097_T18TVR_20260924T200659/T18TVR_20260924T155909_B08_10m_cog.tif"   #NIR

with rasterio.open(red_file) as red_src, rasterio.open(nir_file) as nir_src:
    red = red_src.read(1).astype(np.float32)
    nir = np.full(red.shape, np.nan, dtype=np.float32)
    reproject(
        source=rasterio.band(nir_src, 1),
        destination=nir,
        src_transform=nir_src.transform,
        src_crs=nir_src.crs,
        src_nodata=nir_src.nodata,
        dst_transform=red_src.transform,
        dst_crs=red_src.crs,
        dst_nodata=np.nan,
        resampling=Resampling.average,
    )

# --------------------------------------------------
# Calculate NDVI
# --------------------------------------------------
print("Calculating NDVI")
ndvi = (nir - red) / (nir + red + 1e-10)

# --------------------------------------------------
# Create sample labels
#
# 0 = Water
# 1 = Bare Soil
# 2 = Vegetation
# --------------------------------------------------
print("Labeling NDVI as water(0), vegetation (0.3), soil(inbetween)")
labels = np.zeros(ndvi.shape, dtype=np.uint8)

labels[(ndvi >= 0.0) & (ndvi < 0.3)] = 1
labels[ndvi >= 0.3] = 2

# --------------------------------------------------
# Prepare training data
# --------------------------------------------------
print("Preparing training data by flattening - single line and choosing only valid values")
X = ndvi.flatten().reshape(-1, 1)
y = labels.flatten()

valid = np.isfinite(X[:,0])
X = X[valid]
y = y[valid]

if len(X) > MAX_TRAINING_SAMPLES:
    sample_indices = np.random.default_rng(42).choice(
        len(X), size=MAX_TRAINING_SAMPLES, replace=False
    )
    X = X[sample_indices]
    y = y[sample_indices]

print(f"Using {len(X):,} valid pixels for training and evaluation")

# --------------------------------------------------
# Train/Test Split
# --------------------------------------------------
print("Testing the trained data using randomization of which 20% is tested and which 80% is used as trained data")
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42
)

# --------------------------------------------------
# Neural Network
# --------------------------------------------------
print("Defining a model, to use relu activation and 500 iterations")
model = MLPClassifier(
    hidden_layer_sizes=(10,),
    activation='relu',
    max_iter=500,
    random_state=42
)
print("Fitting the model using the X train and Y train derived in the previous training")
model.fit(X_train, y_train)

# --------------------------------------------------
# Evaluation
# --------------------------------------------------

print("See how good the model works and print classification report")
y_pred = model.predict(X_test)

print(classification_report(y_test, y_pred))

# --------------------------------------------------
# Save model
# --------------------------------------------------
print("Save the model into a pickle file")
with open("ndvi_classifier.pkl", "wb") as f:
    pickle.dump(model, f)

print("Model saved: ndvi_classifier.pkl")