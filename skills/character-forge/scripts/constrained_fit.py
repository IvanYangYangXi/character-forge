"""Small fitting primitives for already identified joints and unsupported strands.
Coordinates in world mm, Z up. Row vectors. No automatic landmark inference.
"""
import numpy as np


def points(x, minimum):
    p = np.asarray(x, float)
    if p.ndim != 2 or p.shape[1] != 3 or len(p) < minimum or not np.isfinite(p).all():
        raise ValueError("expected finite 3D points")
    return p


def pose_block(source, target, joint, joint_target, *, limit_deg, weights=None):
    """Minimize paired squared error under an exact joint anchor and proper rotation.
    Returns M,t for vertices @ M + t. Apply to a whole block or rig, never as a skin mask.
    """
    a, b = points(source, 3), points(target, 3)
    p, q = points([joint, joint_target], 2)
    w = np.ones(len(a)) if weights is None else np.asarray(weights, float)
    if a.shape != b.shape or w.shape != (len(a),) or not np.isfinite(w).all() or np.any(w <= 0):
        raise ValueError("pair landmarks with positive weights")
    if not 0 <= limit_deg <= 180:
        raise ValueError("set a joint-specific angle cap")
    u, s, vt = np.linalg.svd(((a-p)*w[:,None]).T @ (b-q))
    if s[1] <= max(1e-10, s[0]*1e-8):
        raise ValueError("insufficient spread around pivot")
    rot = u @ np.diag([1, 1, np.sign(np.linalg.det(u @ vt))]) @ vt
    angle = np.degrees(np.arccos(np.clip((rot.trace()-1)*.5, -1, 1)))
    if angle > limit_deg + 1e-5:
        raise ValueError(f"rotation {angle:.2f} exceeds joint budget")
    t = q - p @ rot
    residual = np.linalg.norm(a @ rot + t - b, axis=1)
    return rot, t, dict(angle_deg=float(angle), peak_mm=float(residual.max()),
                        rms_mm=float(np.sqrt(np.average(residual**2, weights=w))))


def gravity_guide(guide, *, bend_length_mm, max_iter=4000, tolerance=1e-7):
    """Static, uniform, straight-rest rod. Clamp root and first edge, conserve every edge.
    bend_length_mm = cube root of EI / weight per unit length. No obstacle reactions.
    """
    p = points(guide, 3)
    if not np.isfinite(bend_length_mm) or bend_length_mm < 0 or not 0 < tolerance < 1:
        raise ValueError("invalid bending length or tolerance")
    edge = np.diff(p, axis=0)
    length = np.linalg.norm(edge, axis=1)
    if length.min() < 1e-6:
        raise ValueError("coincident samples")
    initial = edge / length[:,None]
    down = np.array([0., 0., -1.])
    if initial[0] @ down < -.9999:
        raise ValueError("upward tangent needs a bend plane or additional supports")
    # The contribution of each edge to gravitational potential includes all
    # downstream material and half its own weight. Curvature couples neighbours.
    gravity = length * (np.cumsum(length[::-1])[::-1] - length/2)
    spring = bend_length_mm**3 / ((length[:-1]+length[1:])/2)
    def energy(t):
        return float(-gravity @ (t @ down) + spring @ (1-(t[:-1]*t[1:]).sum(axis=1)))
    t = np.tile(down, (len(edge),1))
    t[0] = initial[0]
    for step in range(1,max_iter+1):
        previous = t.copy()
        for parity in (1,2):
            # Exact minimizer for every other unit tangent with its neighbours fixed.
            f = gravity[:,None] * down
            f[1:] += t[:-1]*spring[:,None]
            f[:-1] += t[1:]*spring[:,None]
            free = f[parity::2]
            norm = np.linalg.norm(free, axis=1)
            if np.any(norm < 1e-12) or not np.isfinite(norm).all():
                raise ValueError("ambiguous equilibrium")
            t[parity::2] = free/norm[:,None]
        if np.max(np.linalg.norm(t-previous, axis=1)) <= tolerance:
            break
    else:
        raise ValueError("gravity guide did not converge")
    result = np.vstack((p[0],p[0]+np.cumsum(length[:,None]*t,axis=0)))
    residual = np.max(abs(np.linalg.norm(np.diff(result,axis=0),axis=1)-length))
    return result, dict(iterations=step, length_error_mm=float(residual),
                        energy_before=energy(initial), energy_after=energy(t))
