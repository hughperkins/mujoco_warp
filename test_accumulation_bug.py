#!/usr/bin/env python3
"""Test if efc.h accumulates incorrectly without zeroing."""

import numpy as np
import mujoco
import mujoco_warp as mjw
from mujoco_warp._src import solver
import warp as wp

def test_accumulation_bug():
    """Check if h accumulates across iterations."""
    
    xml = """
    <mujoco>
      <option jacobian="sparse"/>
      <worldbody>
        <body pos="0 0 0.5">
          <joint type="hinge"/>
          <geom type="box" size="0.1 0.1 0.1" mass="0.1"/>
        </body>
        <geom type="plane" pos="0 0 -0.5" size="10 10 0.1"/>
      </worldbody>
    </mujoco>
    """
    
    mjm = mujoco.MjModel.from_xml_string(xml)
    mjd = mujoco.MjData(mjm)
    mujoco.mj_step(mjm, mjd)
    
    m = mjw.put_model(mjm)
    d = mjw.put_data(mjm, mjd, nworld=1)
    
    print(f"is_sparse: {m.opt.is_sparse}")
    print(f"solver: {m.opt.solver}")
    
    # Initialize
    solver.create_context(m, d, grad=True)
    wp.synchronize()
    
    h_iter1 = d.efc.h.numpy()[0, :m.nv, :m.nv].copy()
    print(f"\nIteration 1 h diagonal: {np.diag(h_iter1)}")
    
    # Second iteration WITHOUT zeroing h
    # Temporarily remove zeroing to test
    solver._update_constraint(m, d)
    # Comment out: d.efc.h.zero_()  # This is what should happen
    solver._update_gradient(m, d, use_naive=False)
    wp.synchronize()
    
    h_iter2_no_zero = d.efc.h.numpy()[0, :m.nv, :m.nv].copy()
    print(f"Iteration 2 h diagonal (no zero): {np.diag(h_iter2_no_zero)}")
    
    # Second iteration WITH zeroing h
    d.efc.h.zero_()
    solver._update_gradient(m, d, use_naive=False)
    wp.synchronize()
    
    h_iter2_with_zero = d.efc.h.numpy()[0, :m.nv, :m.nv].copy()
    print(f"Iteration 2 h diagonal (with zero): {np.diag(h_iter2_with_zero)}")
    
    # Compare
    print(f"\nDifference without zero: {np.linalg.norm(h_iter2_no_zero - h_iter1)}")
    print(f"Difference with zero: {np.linalg.norm(h_iter2_with_zero - h_iter1)}")
    
    if np.allclose(h_iter2_no_zero, h_iter1):
        print("\n✓ No accumulation (h stays the same)")
        return True
    else:
        print("\n✗ ACCUMULATION BUG: h changes between iterations without zeroing!")
        print(f"   This means the fix (adding d.efc.h.zero_()) is NECESSARY")
        return False

if __name__ == "__main__":
    test_accumulation_bug()

