#!/usr/bin/env python3
"""Test script to verify naive and tiled JTDAJ implementations produce same results."""

import numpy as np
import mujoco
import mujoco_warp as mjw
from mujoco_warp._src import solver
import warp as wp

def test_naive_vs_tiled():
    """Compare naive vs tiled JTDAJ implementations."""
    
    # Load a simple model
    xml = """
    <mujoco>
      <worldbody>
        <body pos="0 0 1">
          <joint type="free"/>
          <geom type="box" size="0.1 0.1 0.1"/>
        </body>
      </worldbody>
    </mujoco>
    """
    
    mjm = mujoco.MjModel.from_xml_string(xml)
    mjd = mujoco.MjData(mjm)
    
    # Step forward to get some constraints
    mujoco.mj_step(mjm, mjd)
    
    # Convert to warp
    m = mjw.put_model(mjm)
    d = mjw.put_data(mjm, mjd, nworld=1)
    
    print(f"Model nv: {m.nv}")
    print(f"nv_padded: {d.efc.J.shape[2]}")
    print(f"nefc: {d.nefc.numpy()[0]}")
    print(f"is_sparse: {m.opt.is_sparse}")
    
    if m.opt.is_sparse:
        print("Model is sparse, skipping test (only testing dense path)")
        return
    
    # Initialize solver state
    solver.create_context(m, d, grad=False)
    
    # Save initial state
    h_before = wp.clone(d.efc.h)
    
    # Test with naive version
    print("\nTesting naive version...")
    d.efc.h.zero_()
    solver._update_gradient(m, d, use_naive=True)
    wp.synchronize()
    h_naive = d.efc.h.numpy()
    
    # Test with tiled version
    print("Testing tiled version...")
    d.efc.h.zero_()
    solver._update_gradient(m, d, use_naive=False)
    wp.synchronize()
    h_tiled = d.efc.h.numpy()
    
    # Compare results
    print("\nComparing results...")
    diff = np.abs(h_naive - h_tiled)
    max_diff = np.max(diff)
    mean_diff = np.mean(diff)
    
    print(f"Max absolute difference: {max_diff}")
    print(f"Mean absolute difference: {mean_diff}")
    
    # Check for actual DOFs (not padding)
    nv = m.nv
    diff_actual = diff[0, :nv, :nv]
    max_diff_actual = np.max(diff_actual)
    
    print(f"Max difference in actual DOFs: {max_diff_actual}")
    
    if max_diff_actual < 1e-5:
        print("\n✓ PASS: Naive and tiled implementations match!")
        return True
    else:
        print("\n✗ FAIL: Implementations differ significantly!")
        print(f"\nNaive h[0, :5, :5]:\n{h_naive[0, :5, :5]}")
        print(f"\nTiled h[0, :5, :5]:\n{h_tiled[0, :5, :5]}")
        return False

if __name__ == "__main__":
    test_naive_vs_tiled()

