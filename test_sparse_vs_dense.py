#!/usr/bin/env python3
"""Compare sparse vs dense solver outputs."""

import numpy as np
import mujoco
import mujoco_warp as mjw
import warp as wp

def compare_sparse_dense():
    """Compare outputs from sparse and dense paths."""
    
    # Use a model that can be run in both modes (nv around the threshold)
    xml = """
    <mujoco>
      <worldbody>
        <body pos="0 0 1">
          <joint type="free"/>
          <geom type="box" size="0.1 0.1 0.1" mass="1"/>
        </body>
      </worldbody>
    </mujoco>
    """
    
    mjm_sparse = mujoco.MjModel.from_xml_string(xml)
    mjm_sparse.opt.jacobian = mujoco.mjtJacobian.mjJAC_SPARSE
    mjd_sparse = mujoco.MjData(mjm_sparse)
    mujoco.mj_step(mjm_sparse, mjd_sparse)
    
    mjm_dense = mujoco.MjModel.from_xml_string(xml)
    mjm_dense.opt.jacobian = mujoco.mjtJacobian.mjJAC_DENSE
    mjd_dense = mujoco.MjData(mjm_dense)
    mujoco.mj_step(mjm_dense, mjd_dense)
    
    # Convert to warp
    m_sparse = mjw.put_model(mjm_sparse)
    d_sparse = mjw.put_data(mjm_sparse, mjd_sparse, nworld=1)
    
    m_dense = mjw.put_model(mjm_dense)
    d_dense = mjw.put_data(mjm_dense, mjd_dense, nworld=1)
    
    print("SPARSE:")
    print(f"  nv: {m_sparse.nv}, is_sparse: {m_sparse.opt.is_sparse}")
    print(f"  nefc: {d_sparse.nefc.numpy()[0]}")
    
    print("\nDENSE:")
    print(f"  nv: {m_dense.nv}, is_sparse: {m_dense.opt.is_sparse}")
    print(f"  nefc: {d_dense.nefc.numpy()[0]}")
    
    # Run solver on both
    print("\nRunning sparse solver...")
    try:
        mjw.solve(m_sparse, d_sparse)
        wp.synchronize()
        qacc_sparse = d_sparse.qacc.numpy()[0]
        print(f"  ✓ Sparse solver succeeded")
        print(f"  qacc: {qacc_sparse}")
    except Exception as e:
        print(f"  ✗ Sparse solver failed: {e}")
        qacc_sparse = None
    
    print("\nRunning dense solver...")
    try:
        mjw.solve(m_dense, d_dense)
        wp.synchronize()
        qacc_dense = d_dense.qacc.numpy()[0]
        print(f"  ✓ Dense solver succeeded")
        print(f"  qacc: {qacc_dense}")
    except Exception as e:
        print(f"  ✗ Dense solver failed: {e}")
        qacc_dense = None
    
    # Compare
    if qacc_sparse is not None and qacc_dense is not None:
        diff = np.abs(qacc_sparse - qacc_dense)
        print(f"\nMax difference in qacc: {np.max(diff):.6e}")
        if np.max(diff) < 1e-4:
            print("✓ Results match!")
        else:
            print("✗ Results differ significantly!")

if __name__ == "__main__":
    compare_sparse_dense()

