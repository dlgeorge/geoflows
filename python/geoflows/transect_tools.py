import numpy as np
import os

def read_gauge_header(filename):
    with open(filename, 'r') as f:
        for line in f:
            if 'location=' in line:
                parts = line.strip().split('location=(')[1].split(')')[0].split()
                x = float(parts[0])
                y = float(parts[1])
                return (x, y)
    raise ValueError(f"Could not find location in {filename}")

def read_gauge_data(filename):
    data = []
    with open(filename, 'r') as f:
        for line in f:
            if line.startswith('#') or not line.strip():
                continue
            values = [float(val) for val in line.strip().split()]
            data.append(values)
    return np.array(data)

def compute_segment_normals(coords):
    """Compute unit normal vectors for each segment between adjacent points."""
    normals = []
    for j in range(len(coords) - 1):
        (x1, y1), (x2, y2) = coords[j], coords[j+1]
        dx = x2 - x1
        dy = y2 - y1
        nx, ny = -dy, dx  # Rotate tangent 90° counter-clockwise
        norm = np.hypot(nx, ny)
        normals.append((nx / norm, ny / norm))
    return normals

def compute_discharge(gauge_ids, gauge_dir='.', file_template='gauge{0:05d}.txt'):
    files = [os.path.join(gauge_dir, file_template.format(gid)) for gid in gauge_ids]

    coords = [read_gauge_header(f) for f in files]
    raw_data = [read_gauge_data(f) for f in files]
    raw_times = [d[:, 1] for d in raw_data]

    # Union of all unique times, clipped to domain where all gauges have data
    time_set = set()
    for tarr in raw_times:
        time_set.update(tarr.tolist())
    full_union = np.array(sorted(time_set))
    tmin = max(t[0] for t in raw_times)
    tmax = min(t[-1] for t in raw_times)
    time = full_union[(full_union >= tmin) & (full_union <= tmax)]

    n_times = len(time)
    n_gauges = len(gauge_ids)

    # Interpolate hu and hv onto common time grid
    hu_interp = np.zeros((n_gauges, n_times))
    hv_interp = np.zeros((n_gauges, n_times))
    for g in range(n_gauges):
        t_raw = raw_times[g]
        hu_raw = raw_data[g][:, 2]
        hv_raw = raw_data[g][:, 3]
        hu_interp[g, :] = np.interp(time, t_raw, hu_raw)
        hv_interp[g, :] = np.interp(time, t_raw, hv_raw)

    # Compute normals and segment lengths
    normals = compute_segment_normals(coords)
    lengths = [np.linalg.norm(np.array(coords[j+1]) - np.array(coords[j]))
               for j in range(n_gauges - 1)]

    # Compute discharge
    discharge_series = []
    for i in range(n_times):
        qn_total = 0.0
        for j in range(n_gauges - 1):
            hu_j, hv_j = hu_interp[j, i], hv_interp[j, i]
            hu_jp1, hv_jp1 = hu_interp[j+1, i], hv_interp[j+1, i]
            nx, ny = normals[j]

            flux_j = hu_j * nx + hv_j * ny
            flux_jp1 = hu_jp1 * nx + hv_jp1 * ny
            discharge = 0.5 * (flux_j + flux_jp1) * lengths[j]
            qn_total += discharge
        discharge_series.append(qn_total)

    discharge_series = np.array(discharge_series)

    # Compute cumulative discharge
    dt = np.diff(time)
    cumulative = np.zeros_like(discharge_series)
    cumulative[1:] = np.cumsum(0.5 * (discharge_series[:-1] + discharge_series[1:]) * dt)

    return time, discharge_series, cumulative

def write_output(filename, time, discharge, cumulative):
    with open(filename, 'w') as f:
        f.write('# time  discharge  cumulative_discharge\n')
        for t, q, cq in zip(time, discharge, cumulative):
            f.write(f'{t:.6e} {q:.6e} {cq:.6e}\n')

# === Example usage ===
if __name__ == '__main__':
    gauge_ids = [1, 2, 3, 4, 5]  # Ordered list along the transect
    time, qn, qn_cum = compute_discharge(gauge_ids)
    write_output('transect_discharge.txt', time, qn, qn_cum)
