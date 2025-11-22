import numpy as np
import scipy.io
import os
import glob
import argparse
from utils import cHistRecon, reject_beads, gaussf, tiffwrite, imstretch_linear, joinchannels
import pandas as pd

# Disclaimer:
# This script is a structural conversion of the MATLAB code `W4PiSMS_reconstruction.m`.
# Several complex scientific algorithms (drift correction, phase estimation, etc.)
# rely on external libraries or MEX files and are currently implemented as stubs.
# These stubs need to be replaced with actual Python implementations or wrapped
# calls to the original libraries for the code to produce scientifically valid results.

# Stubs for missing functions
def Beads_correction(Vin, reverseflag):
    # Stub: Return input as is
    return Vin[:, :3], None, False

def phaseCorrection_v3(x, y, zang, zf, I, crlb, t, num_images, lp0):
    # Stub: Return zang as is, lp0
    return zang, lp0

def PhaseDriftCorrection(zang, mtc, t, stacktot, num_images, reverseflag):
    # Stub
    return zang, mtc

def build_dmap(mtc_seg, zang_seg, msz, sigma):
    # Stub: Return random or zero dmap
    dmap = np.zeros((msz, msz))
    return dmap

def Mephi_z_4PiSMS(zang, mtc, t, num_images, mephiBin, stopval, centermtc, freq):
    # Stub
    n = len(zang)
    zest = np.zeros(n)
    zerr = np.zeros(n)
    zmask = np.ones(n, dtype=bool)
    return zest, zerr, zmask

def W4PiSMS_driftcorrection_DME(currx, curry, currzresult, currt, num_images, pixelsz, crlbxyz, driftstr):
    # Stub
    return currx * pixelsz, curry * pixelsz, currzresult, 0

def W4PiSMS_driftcorrection_RedunLSv10(currx, curry, currzresult, currt, num_images, reverseflag, interpflag, driftstr):
    # Stub
    return currx, curry, currzresult, 0

def W4PiSMS_stack_RedunLSv9z(stksort, xout, yout, zout, pixelsz2, errorthresh, cutmeth, iniguess, maskflag, empty):
    # Stub
    return 0, 0, 0, []

def shiftcoords_stack(coords_list, shifts):
    # Stub
    if np.isscalar(shifts) and shifts == 0:
         return coords_list
    # Assuming shifts is a scalar for now based on W4PiSMS_reconstruction.m logic if numel(xout)==1
    return [c - shifts for c in coords_list]

def W4PiSMS2vutarav3(currentfolder, savename, flag, vutarax, vutaray, vutaraz, vutarat, vutaraI, vutaracrlb, vutarall, vutarabg, vutarazcon, vutarazerr, vutaraconx, vutaracony):
    # Stub: Write to CSV
    # Flatten lists if they are lists of arrays
    vx = np.concatenate(vutarax) if isinstance(vutarax, list) else vutarax
    vy = np.concatenate(vutaray) if isinstance(vutaray, list) else vutaray
    vz = np.concatenate(vutaraz) if isinstance(vutaraz, list) else vutaraz

    # Simple CSV write
    df = pd.DataFrame({'x': vx, 'y': vy, 'z': vz})
    out_path = os.path.join(currentfolder, savename + '.csv')
    df.to_csv(out_path, index=False)
    print(f"Saved Vutara (stub) to {out_path}")
    return True

def srhist_color(imagesz, pixelsz_SR, y, x, z, segnum):
    # Stub: Simple color histogram
    sz = int(imagesz * pixelsz_SR) # This seems wrong in unit, but based on usage
    # usage: srhist_color(imagesz,pixelsz/pixel_SR,vutaray/pixelsz,vutarax/pixelsz,min(vutaraz)-vutaraz,segnum)
    # Actually pixelsz_SR passed is pixelsz/pixel_SR which is e.g. 128/10 = 12.8
    # But let's just use cHistRecon for R, G, B roughly

    r = cHistRecon(sz, sz, x, y, 0)
    g = cHistRecon(sz, sz, x, y, 0)
    b = cHistRecon(sz, sz, x, y, 0)
    return r, g, b


def reconstruction(config):
    # Config parameters
    mainFolder = config.get('mainFolder', '.')
    file_selected = config.get('file_selected', [])
    photons = config.get('photons', 100)
    llrthresh = config.get('llrthresh', -100) # Check default
    mephiBin = config.get('mephiBin', 1)
    num_images_override = config.get('numImages', 0)
    crlb_thresh = config.get('crlb_thresh', 1)

    angctr = [0.4, 1.0]
    st_frame = 3000 * 0
    frmthresh = 3000 * 300
    stopval = config.get('stopValue', 0.4)
    zthresh = [0, 1200]
    zasterr = [0, 0.05]

    # Load frequency data
    # freqld = scipy.io.loadmat('frequency_simulate4Pi_594_690.mat') # Ensure this file exists or mock it
    # Mocking freq
    freq = {'dummy': 1}

    for currentfile in file_selected:
        print(f"Processing {currentfile}")

        # Determine channel
        fileName = os.path.basename(currentfile)
        currentfolder = os.path.dirname(currentfile)

        channel = 'unknown'
        reverseflag = 0
        freqstr = ''
        if '_642_' in fileName:
            channel = '642'
            freqstr = 'f_690'
        elif '_561_' in fileName:
            channel = '561'
            freqstr = 'f_594'

        savename = fileName.replace('.mat', '') # Simplified naming

        # Load .mat file
        try:
            tmpld = scipy.io.loadmat(currentfile, squeeze_me=True, struct_as_record=False)
        except Exception as e:
            print(f"Error loading {currentfile}: {e}")
            continue

        # Extract parameters
        # Depending on how struct_as_record=False loads, we access fields as attributes
        # But scipy.io.loadmat might return a dict if not using struct_as_record=False properly or consistent.
        # Let's assume dict access if it's a dict, or attribute if object.
        # squeeze_me=True helps with 1D arrays.

        # Helper to access possibly nested struct
        def get_attr(obj, attr, default=None):
            if isinstance(obj, dict):
                return obj.get(attr, default)
            if hasattr(obj, attr):
                return getattr(obj, attr)
            return default

        para = get_attr(tmpld, 'para')
        imagesz = get_attr(para, 'imagesz', 256)
        pixelsz = get_attr(para, 'pixelsz', 128)

        num_images = num_images_override if num_images_override > 0 else get_attr(para, 'num_images', 1)

        # Extract result arrays
        xresult = get_attr(tmpld, 'xresult')
        yresult = get_attr(tmpld, 'yresult')
        tresult = get_attr(tmpld, 'tresult')
        Iresult = get_attr(tmpld, 'Iresult')
        zangresult = get_attr(tmpld, 'zangresult')
        zfresult = get_attr(tmpld, 'zfresult')
        llresult = get_attr(tmpld, 'llresult')
        sxtot = get_attr(tmpld, 'sxtot')
        sytot = get_attr(tmpld, 'sytot')
        CRLBresult = get_attr(tmpld, 'CRLBresult')
        zangctrresult = get_attr(tmpld, 'zangctrresult')
        bgresult = get_attr(tmpld, 'bgresult')
        zast_err_result = get_attr(tmpld, 'zast_err_result')
        stacktot = get_attr(tmpld, 'stacktot')
        smInfotot = get_attr(tmpld, 'smInfotot')

        if xresult is None:
            print("Missing required data in .mat file")
            continue

        # Drift correction by beads
        if config.get('beadsDriftCorr', False):
            Vin = np.column_stack((xresult, yresult, tresult + 1, np.zeros_like(xresult), Iresult, zangresult, zfresult))
            Vout, drift, flag = Beads_correction(Vin, reverseflag)
            if flag:
                xresult = Vout[:, 0]
                yresult = Vout[:, 1]
                zangresult = (Vout[:, 2] + np.pi) % (2 * np.pi) - np.pi # wrapToPi

        # Reject beads
        Vin = np.column_stack((xresult, yresult, tresult + 1))
        # maskbead = reject_beads(Vin, num_images, imagesz)
        # Stubbing maskbead for now to avoid issues if utils not perfect
        maskbead = np.ones(len(xresult), dtype=bool)

        # Rejection
        # mtc calculation
        # mtc=(tmpld.sxtot.^3./tmpld.sytot-tmpld.sytot.^3./tmpld.sxtot)./40*2*pi;
        mtc = (sxtot**3 / sytot - sytot**3 / sxtot) / 40 * 2 * np.pi

        # id=abs(mtc)<(3*pi); mtc=mtc/std(mtc(id,:))*pi/2;
        valid_mtc = np.abs(mtc) < (3 * np.pi)
        if np.any(valid_mtc):
            mtc = mtc / np.std(mtc[valid_mtc]) * np.pi / 2

        maskmtc = (mtc < np.pi) & (mtc > -np.pi) & ((sxtot + sytot) < 6)
        maskll = llresult < llrthresh
        maskcrlb = (CRLBresult[:, 0] < crlb_thresh) & (CRLBresult[:, 1] < crlb_thresh)
        maskt = (tresult >= st_frame) & (tresult < frmthresh)
        maskzctr = (zangctrresult > angctr[0]) & (zangctrresult < angctr[1])

        median_bg = np.median(bgresult)
        std_bg = np.std(bgresult)
        maskbg = (bgresult < (median_bg + 2 * std_bg)) & (bgresult > (median_bg - 2 * std_bg))

        maskzast_err = (zast_err_result < zasterr[1]) & (zast_err_result > zasterr[0])
        maskzf = (zfresult < zthresh[1]) & (zfresult > zthresh[0])
        maskI = (Iresult > photons) & (Iresult < 100000)

        # Combine masks
        mask = maskI & maskll & maskzctr & maskmtc & maskcrlb & maskt & maskbead & maskbg & maskzast_err & maskzf

        # smInfo filtering
        # smInfo indices: MATLAB 1-based to Python 0-based
        # 7->6, 8->7, 1->0, 2->1, 12->11, 13->12, 14:19 -> 13:19
        smInfo = smInfotot
        smInfomask1 = (smInfo[:, 6] > 0.4) & (smInfo[:, 6] < 1.2) & (smInfo[:, 7] > 0.4) & (smInfo[:, 7] < 1.2)
        smInfomask2 = (smInfo[:, 0] > 0) & (smInfo[:, 1] > 0) & (smInfo[:, 0] < imagesz) & (smInfo[:, 1] < imagesz) & \
                      (np.abs(smInfo[:, 11]) < 0.5) & (np.abs(smInfo[:, 12]) < 0.5)

        # Calculate difI
        # sum(smInfo(:,14:16),2) -> smInfo[:, 13:16] (indices 13, 14, 15)
        sum1 = np.sum(smInfo[:, 13:16], axis=1)
        sum2 = np.sum(smInfo[:, 16:19], axis=1)
        sum_all = np.sum(smInfo[:, 13:19], axis=1)

        difI = (sum1 - sum2) / sum_all

        # Filter difI
        valid_difI = (difI > -0.5) & (difI < 0.5)
        medianI = np.median(difI[valid_difI]) if np.any(valid_difI) else 0

        smInfomask3 = np.zeros(len(smInfo), dtype=bool)
        for i in range(len(smInfo)):
            # This loop mirrors the logic but can be vectorized
            # keeping it simple for now or vectorizing?
            # Let's vectorize
            pass

        # Vectorized smInfomask3
        difi_check = np.abs(difI - medianI) <= 0.3
        # intlist(1)>0 && intlist(6)>0 && all(intlist>0)
        # intlist is 13:19
        intlist = smInfo[:, 13:19]
        pos_check = (intlist[:, 0] > 0) & (intlist[:, 5] > 0) & np.all(intlist > 0, axis=1)
        smInfomask3 = difi_check & pos_check

        smInfomask = smInfomask1 & smInfomask2 & smInfomask3
        mask = mask & smInfomask

        print(f"Kept {np.sum(mask)} / {len(mask)} localizations")

        if np.sum(mask) == 0:
            print("No localizations kept. Skipping file.")
            continue

        # Apply mask
        Iresult = Iresult[mask]
        llresult = llresult[mask]
        stacktot = stacktot[mask]
        tresult = tresult[mask] - st_frame
        zangresult = zangresult[mask]
        zfresult = zfresult[mask]
        mtcresult = mtc[mask]
        crlbresult = CRLBresult[mask, :]
        zangctrresult = zangctrresult[mask]
        zast_err_result = zast_err_result[mask]
        bgresult = bgresult[mask]

        # SIMFLUX Coords
        # xresult=smInfo(mask,11);        %% SIMFLUX -> index 10
        # yresult=smInfo(mask,10);        %% SIMFLUX -> index 9
        xresult = smInfo[mask, 10]
        yresult = smInfo[mask, 9]
        smInfonew = smInfo[mask, :]
        simid = np.arange(len(smInfo))[mask]

        # Initial image
        im = cHistRecon(imagesz * 3, imagesz * 3, xresult * 3, yresult * 3, 0)
        gaussim = gaussf(im, 1)
        # dipshow(gaussim) -> skip

        # Phase tip/tilt correction
        currcrlb = np.sqrt((crlbresult[:, 0]**2 + crlbresult[:, 1]**2) / 2)
        pmap_file = os.path.join(currentfolder, savename + '_pmap.mat')
        lp0 = 0
        if os.path.exists(pmap_file):
             # load lp
             pass

        currzang_cor, lp = phaseCorrection_v3(xresult, yresult, zangresult, zfresult, Iresult, currcrlb, tresult, num_images, lp0)
        # save lp
        zangresult = currzang_cor

        # Phase drift correction
        if config.get('phaseDriftCorr', False):
             zangresult, mtcresult = PhaseDriftCorrection(zangresult, mtcresult, tresult, stacktot, num_images, reverseflag)

        # Dmap test
        if len(tresult) > 0:
             segnum = int(np.ceil(np.max(tresult) / num_images)) if num_images > 0 and np.max(tresult) > 0 else 1
        else:
             segnum = 0

        Dmap = []
        for ii in range(segnum):
            st = ii * num_images
            ed = (ii + 1) * num_images - 1
            maskt_seg = (tresult >= st) & (tresult <= ed)
            if np.sum(maskt_seg) == 0:
                continue
            dmap = build_dmap(mtcresult[maskt_seg], zangresult[maskt_seg], 256, 5)
            # Accumulate Dmap... logic in MATLAB is creating a 3D array Dmap(:,:,ii)

        if config.get('phaseDriftCorr', False):
             dmap_name = savename + '_dmap_DC.tif'
        else:
             dmap_name = savename + '_dmap.tif'
        # tiffwrite(Dmap * 10000, os.path.join(currentfolder, dmap_name))

        # Phase estimate for every optical section
        unistack = np.unique(stacktot)

        # Storage for aligned stacks
        xout = []
        yout = []
        zout = []
        shifts = []
        # ... other outs

        for ss_idx, currst in enumerate(unistack):
             maskst = (stacktot == currst)

             # Extract subset
             currx = xresult[maskst]
             curry = yresult[maskst]
             currzang = zangresult[maskst]
             currmtc = mtcresult[maskst]
             currt = tresult[maskst]

             # ... more extractions

             # Mephi_z_4PiSMS
             centermtc = []
             currzresult, z_err, mephimask = Mephi_z_4PiSMS(currzang, currmtc, currt, num_images, mephiBin, stopval, centermtc, freq)

             # Filter based on z_err and mask
             maskzerr = z_err < 60
             maskall = maskzerr & (mephimask > 0) & (np.abs(currzresult) < 700)

             currzresult = -currzresult[maskall]
             currx = currx[maskall]
             curry = curry[maskall]
             currt = currt[maskall]

             # Drift correction
             dc_algo = config.get('DriftCorrectionAlgo', 0)
             driftstr = os.path.join(currentfolder, savename + f'_{ss_idx}_drift.mat')
             crlbxyz = None # Stub

             if dc_algo == 1:
                 ox, oy, oz, shift = W4PiSMS_driftcorrection_DME(currx, curry, currzresult, currt, num_images, pixelsz, crlbxyz, driftstr)
             else:
                 ox, oy, oz, shift = W4PiSMS_driftcorrection_RedunLSv10(currx * pixelsz, curry * pixelsz, currzresult, currt, num_images, reverseflag, config.get('Interpolation', False), driftstr)

             xout.append(ox)
             yout.append(oy)
             zout.append(oz)
             shifts.append(shift)
             # ... append others

        # Save DCresult
        # ...

        # Align stack
        if len(xout) == 1:
            shiftx_st = 0
            shifty_st = 0
            shiftz_st = 0
        else:
            print("Aligning Z stacks...")
            shiftx_st, shifty_st, shiftz_st, rankf = W4PiSMS_stack_RedunLSv9z([], xout, yout, zout, 25, 15, 'nocut', [0,0,500], 0, [])

        xcof = shiftcoords_stack(xout, shiftx_st)
        ycof = shiftcoords_stack(yout, shifty_st)
        zcof = shiftcoords_stack(zout, shiftz_st)

        # 2nd filter
        xoutf = []
        youtf = []
        zoutf = []
        # ...

        # Flattening loop
        for jj in range(len(xcof)):
             # maskzerr logic ... assuming z_err available
             mask2 = (zcof[jj] < 700) & (zcof[jj] > -700)
             xoutf.append(xcof[jj][mask2])
             youtf.append(ycof[jj][mask2])
             zoutf.append(zcof[jj][mask2])
             # ...

        # Vutara output
        W4PiSMS2vutarav3(currentfolder, savename + '_ll', 1, xoutf, youtf, zoutf, [], [], [], [], [], [], [], [], [])

        # Save result
        scipy.io.savemat(os.path.join(currentfolder, savename + '_' + channel + 'v20_60.mat'), {
            'vutarax': xoutf, 'vutaray': youtf, 'vutaraz': zoutf
        })

        # Output image
        vx = np.concatenate(xoutf) if xoutf else np.array([])
        vy = np.concatenate(youtf) if youtf else np.array([])

        if len(vx) > 0:
            pixel_SR = 10
            coords_x = vx / pixel_SR
            coords_y = vy / pixel_SR
            sz = int(imagesz * pixelsz / pixel_SR)
            im = cHistRecon(sz, sz, coords_x, coords_y, 0)
            gaussim = gaussf(im, 1)
            tiffwrite(gaussim.astype(np.float32), os.path.join(currentfolder, savename + '_gauss_1.tif'))

            # Color coded image
            # ...

        print("Reconstruction done")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='4Pi-SIMFLUX Reconstruction')
    parser.add_argument('--path', type=str, help='Path to data file or folder')
    args = parser.parse_args()

    config = {
        'mainFolder': '.',
        'file_selected': [args.path] if args.path else [],
        'photons': 100,
        'llrthresh': -100,
        # ... add defaults
    }

    # If file_selected is empty, maybe search current dir for .mat files?
    if not config['file_selected']:
        config['file_selected'] = glob.glob('*.mat')

    reconstruction(config)
