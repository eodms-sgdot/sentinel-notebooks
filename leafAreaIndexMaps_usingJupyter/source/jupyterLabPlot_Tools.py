def plot_RGB_cog(rgb):
    # Normalize to [0, 1] for display
    rgb_normalized = rgb.astype(np.float32)
    rgb_normalized /= rgb_normalized.max()

    # Plot using matplotlib
    plt.figure(figsize=(10, 10))
    plt.imshow(rgb_normalized)
    plt.title("RGB Composite")
    plt.axis('off')
    plt.show()

def plot_band_cog(band_cog_file):
    # Path to your COG file
    cog_path = band_cog_file

    # Open and read the first band
    with rasterio.open(cog_path) as src:
        band1 = src.read(1)

    # Plot the band
    plt.figure(figsize=(10, 8))
    plt.imshow(band1, cmap='gray')
    #aoi_gdf.to_crs(utm_crs).plot(ax=axes[0], facecolor='none', edgecolor='brown', linewidth=2)
    plt.colorbar(label='Pixel values')
    plt.title('Single Band Visualization of COG')
    plt.xlabel('Column Index')
    plt.ylabel('Row Index')
    plt.show()