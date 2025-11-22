import numpy as np
import scipy.io
import os
import unittest
from utils import cHistRecon, reject_beads
from reconstruction import reconstruction

class TestReconstruction(unittest.TestCase):
    def setUp(self):
        # Create a mock .mat file
        self.test_file = 'test_data.mat'

        # Mock data structure matching what reconstruction.py expects
        # para struct
        para = {'imagesz': 256, 'pixelsz': 128, 'num_images': 100}

        # Arrays
        n = 1000
        xresult = np.random.rand(n) * 256
        yresult = np.random.rand(n) * 256
        tresult = np.arange(n)
        Iresult = np.random.rand(n) * 1000 + 200
        zangresult = np.random.rand(n) * np.pi
        zfresult = np.random.rand(n) * 1000
        llresult = np.random.rand(n) * -50
        sxtot = np.ones(n) * 1.5
        sytot = np.ones(n) * 1.5
        CRLBresult = np.random.rand(n, 5) * 0.01
        zangctrresult = np.ones(n) * 0.8
        bgresult = np.random.rand(n) * 10
        zast_err_result = np.zeros(n)
        stacktot = np.zeros(n)

        # smInfotot
        # Python index: 0->1, 1->2...
        # 0: x, 1: y
        # 6: conx, 7: cony (indices 6, 7 in 0-based are 7, 8 in 1-based)
        # 9: y, 10: x (SIMFLUX)
        smInfotot = np.zeros((n, 20))
        smInfotot[:, 0] = xresult # 1
        smInfotot[:, 1] = yresult # 2
        smInfotot[:, 6] = 0.8 # 7
        smInfotot[:, 7] = 0.8 # 8
        smInfotot[:, 9] = yresult # 10
        smInfotot[:, 10] = xresult # 11
        smInfotot[:, 13:19] = 100 # Intensities

        data = {
            'para': para,
            'xresult': xresult,
            'yresult': yresult,
            'tresult': tresult,
            'Iresult': Iresult,
            'zangresult': zangresult,
            'zfresult': zfresult,
            'llresult': llresult,
            'sxtot': sxtot,
            'sytot': sytot,
            'CRLBresult': CRLBresult,
            'zangctrresult': zangctrresult,
            'bgresult': bgresult,
            'zast_err_result': zast_err_result,
            'stacktot': stacktot,
            'smInfotot': smInfotot
        }

        scipy.io.savemat(self.test_file, data)

    def tearDown(self):
        # Clean up
        if os.path.exists(self.test_file):
            os.remove(self.test_file)
        if os.path.exists('test_data_gauss_1.tif'):
            os.remove('test_data_gauss_1.tif')
        if os.path.exists('test_data_ll'):
             import shutil
             # shutil.rmtree('test_data_ll') # It creates a directory? stub says os.path.join(currentfolder, savename + '_ll') passed to W4PiSMS2vutarav3
             # But the stub creates a csv file at os.path.join(currentfolder, savename + '_ll.csv') if I read correctly?
             # Wait: out_path = os.path.join(currentfolder, savename + '.csv') in stub.
             # Ah, the stub uses savename as part of csv name.
             pass
        # Clean up other generated files
        for f in ['test_data_unknownv20_60.mat', 'test_data_ll.csv']:
            if os.path.exists(f):
                os.remove(f)

    def test_reconstruction_run(self):
        config = {
            'mainFolder': '.',
            'file_selected': [self.test_file],
            'photons': 100,
        }
        try:
            reconstruction(config)
        except Exception as e:
            self.fail(f"Reconstruction raised exception: {e}")

    def test_utils(self):
        x = np.array([10, 20, 30])
        y = np.array([10, 20, 30])
        H = cHistRecon(50, 50, x, y)
        self.assertEqual(H.shape, (50, 50))
        self.assertTrue(H[10, 10] > 0)

if __name__ == '__main__':
    unittest.main()
