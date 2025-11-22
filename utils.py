import numpy as np
import os
import glob
from scipy.ndimage import gaussian_filter
import tifffile

def cHistRecon(sz_x, sz_y, x, y, zoom=0):
    """
    Creates a 2D histogram from coordinates x and y.
    Mirrors cHistRecon MEX file behavior approximately.
    """
    # MATLAB cHistRecon arguments: (sz, sz, x, y, 0)
    # It seems to create an image of size sz_x * sz_y.
    # Coordinates x and y are floating point.

    # Check if x or y is empty
    if len(x) == 0 or len(y) == 0:
        return np.zeros((sz_y, sz_x))

    # Note: numpy histogram2d bins are defined by edges.
    # We need to ensure the bins cover the range [0, sz].
    # Assuming x and y are 0-indexed or 1-indexed? MATLAB is 1-indexed.
    # Usually localization data is in pixels.

    # We will use histogram2d.
    # The 'range' argument can force the output size.
    H, _, _ = np.histogram2d(y, x, bins=[sz_y, sz_x], range=[[0, sz_y], [0, sz_x]])
    return H

def subdir(path):
    """
    Recursively finds all subdirectories.
    Returns a list of full paths.
    """
    subdirs = [x[0] for x in os.walk(path)]
    return subdirs

def tiffwrite(image, filename):
    """
    Writes an image to a TIFF file.
    """
    # Handle data types if necessary (e.g., float to uint16/uint8 or keep as float)
    tifffile.imwrite(filename, image)

def reject_beads(V, fnum, sz):
    """
    Rejects beads based on localization density.
    V: Nx4 array (x, y, t, ...)
    fnum: number of frames per segment?
    sz: image size
    """
    # V is [x, y, t, ...]
    # Mirrors reject_beads.m

    maskout = np.ones(V.shape[0], dtype=bool)
    # V[:, 3] seems to be time/frame index (1-based in MATLAB?)
    # Python uses 0-based usually, but let's assume input V maintains whatever it had.

    if V.shape[0] == 0:
        return maskout

    max_t = np.max(V[:, 2]) # Assuming 3rd column is index 2
    L = int(np.ceil(max_t / fnum))

    for i in range(1, L + 1):
        st = (i - 1) * fnum # +1 in MATLAB, so st matches start
        et = i * fnum

        # Adjust for 0-based vs 1-based if necessary.
        # Assuming V[:, 2] is frame number.

        idx = (V[:, 2] >= st) & (V[:, 2] <= et)
        V1 = V[idx, :]

        if V1.shape[0] == 0:
            continue

        # Call cHistRecon
        im = cHistRecon(sz, sz, V1[:, 0], V1[:, 1], 0)

        # Find peaks > 300
        cy, cx = np.where(im > 300) # numpy returns rows (y), cols (x)

        l = len(cx)
        for j in range(l):
            xx = cx[j]
            yy = cy[j]
            # dist
            dist = np.sqrt((V1[:, 0] - xx)**2 + (V1[:, 1] - yy)**2)
            ix = dist < 3

            # Identify indices in original V
            # We need to map back the rejection to maskout
            # We can iterate or use indices

            # Actually V1 is a slice/copy.
            # We need to update maskout at positions corresponding to idx and ix

            subset_indices = np.where(idx)[0]
            maskout[subset_indices[ix]] = False

    return maskout

def gaussf(image, sigma):
    """
    Gaussian filter.
    """
    return gaussian_filter(image, sigma=sigma)

def imstretch_linear(image, in_min, in_max, out_min, out_max):
    """
    Linear contrast stretch.
    """
    # Clip input
    img = np.clip(image, in_min, in_max)
    # Scale
    if in_max == in_min:
        return np.zeros_like(image) + out_min

    scale = (out_max - out_min) / (in_max - in_min)
    img = (img - in_min) * scale + out_min
    return img

def joinchannels(mode, r, g, b):
    """
    Joins channels into a color image.
    """
    if mode == 'RGB':
        # Stack along last axis
        return np.stack((r, g, b), axis=-1)
    return None
