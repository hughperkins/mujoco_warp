#!/usr/bin/env python3
"""Debug script to check if dense path produces valid outputs."""

import numpy as np
import mujoco
import mujoco_warp as mjw
from mujoco_warp._src import solver
import warp as wp

def test_dense_path():
    """Check if dense path produces valid values."""
    
    # Load a simple model - force dense by keeping nv small
    xml = """
    <mujoco>
      <option jacobian="dense"/>
      <worldbody>
        <body pos="0 0 0.5">
          <joint type="hinge"/>
          <geom type="box" size="0.1 0.1 0.1"/>
        </body>
      </worldbody>
    </mujoco>
    """
    
    mjm = mujoco.MjModel.from_xml_string(xml)
    mjd = mujoco.MjData(mjm)
    
    # Step forward
    mujoco.mj_step(mjm, mjd)
    
    # Convert to warp
    m = mjw.put_model(mjm)
    d = mjw.put_data(mjm, mjd, nworld=1)
    
    print(f"Model nv: {m.nv}")
    print(f"nv_padded: {d.efc.J.shape[2]}")
    print(f"nefc: {d.nefc.numpy()[0]}")
    print(f"is_sparse: {m.opt.is_sparse}")
    print(f"solver type: {m.opt.solver}")
    
    if m.opt.is_sparse:
        print("ERROR: Model is sparse, should be dense!")
        return False
    
    # Check initial qM
    qM = d.qM.numpy()[0, :m.nv, :m.nv]
    print(f"\nqM shape: {qM.shape}")
    print(f"qM has NaN: {np.isnan(qM).any()}")
    print(f"qM has Inf: {np.isinf(qM).any()}")
    print(f"qM min/max: {np.min(qM):.6f} / {np.max(qM):.6f}")
    print(f"qM diagonal: {np.diag(qM)}")
    
    # Initialize solver state
    print("\nInitializing solver context...")
    solver.create_context(m, d, grad=True)
    wp.synchronize()
    
    # Check efc.h after gradient update
    h = d.efc.h.numpy()[0, :m.nv, :m.nv]
    print(f"\nefc.h shape: {h.shape}")
    print(f"efc.h has NaN: {np.isnan(h).any()}")
    print(f"efc.h has Inf: {np.isinf(h).any()}")
    print(f"efc.h min/max: {np.min(h):.6f} / {np.max(h):.6f}")
    print(f"efc.h diagonal: {np.diag(h)}")
    
    # Check Mgrad
    Mgrad = d.efc.Mgrad.numpy()[0, :m.nv]
    print(f"\nefc.Mgrad shape: {Mgrad.shape}")
    print(f"efc.Mgrad has NaN: {np.isnan(Mgrad).any()}")
    print(f"efc.Mgrad has Inf: {np.isinf(Mgrad).any()}")
    print(f"efc.Mgrad min/max: {np.min(Mgrad):.6f} / {np.max(Mgrad):.6f}")
    print(f"efc.Mgrad: {Mgrad}")
    
    # Check if h is positive definite
    try:
        np.linalg.cholesky(h)
        print("\n✓ efc.h is positive definite")
        return True
    except np.linalg.LinAlgError as e:
        print(f"\n✗ efc.h is NOT positive definite: {e}")
        print(f"Eigenvalues: {np.linalg.eigvalsh(h)}")
        return False

if __name__ == "__main__":
    success = test_dense_path()
    exit(0 if success else 1)

