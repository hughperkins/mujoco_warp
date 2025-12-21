#!/usr/bin/env python3
"""Minimal reproducer for dense path issue."""

import numpy as np
import mujoco
import mujoco_warp as mjw
import warp as wp

def minimal_test():
    """Simplest possible test of dense solver."""
    
    # Very simple pendulum
    xml = """
    <mujoco>
      <option jacobian="dense"/>
      <worldbody>
        <body pos="0 0 0">
          <joint name="hinge" type="hinge" axis="0 1 0"/>
          <geom type="capsule" size="0.01" fromto="0 0 0 0 0 0.1" mass="0.1"/>
        </body>
        <geom type="plane" pos="0 0 -0.5" size="10 10 0.1"/>
      </worldbody>
    </mujoco>
    """
    
    mjm = mujoco.MjModel.from_xml_string(xml)
    mjd = mujoco.MjData(mjm)
    
    print(f"nv: {mjm.nv}")
    print(f"Jacobian type: {mjm.opt.jacobian}")
    
    # Run MuJoCo solver
    print("\n=== MuJoCo native solver ===")
    for i in range(5):
        mujoco.mj_step(mjm, mjd)
        print(f"Step {i}: qvel={mjd.qvel[0]:.6f}, qacc={mjd.qacc[0]:.6f}")
    
    # Reset
    mujoco.mj_resetData(mjm, mjd)
    
    # Run Warp solver
    print("\n=== Warp solver ===")
    m = mjw.put_model(mjm)
    d = mjw.put_data(mjm, mjd, nworld=1)
    
    print(f"is_sparse: {m.opt.is_sparse}")
    print(f"solver: {m.opt.solver}")
    
    for i in range(5):
        try:
            mjw.step(m, d)
            wp.synchronize()
            qvel = d.qvel.numpy()[0, 0]
            qacc = d.qacc.numpy()[0, 0]
            print(f"Step {i}: qvel={qvel:.6f}, qacc={qacc:.6f}")
            
            # Check for invalid values
            if np.isnan(qvel) or np.isnan(qacc) or np.isinf(qvel) or np.isinf(qacc):
                print(f"  ✗ ERROR: Invalid values detected!")
                return False
        except Exception as e:
            print(f"  ✗ ERROR: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    print("\n✓ Test passed!")
    return True

if __name__ == "__main__":
    success = minimal_test()
    exit(0 if success else 1)

