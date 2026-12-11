// Port of lray: same scene, same f32 math, 8 threads over row slices, writes render.ppm.
// No fast-math in Rust (lray is built with -ffast-math). usage: rray [threads]
use std::io::Write;
const SX: [f32; 4] = [0.0, -1.3, 1.3, 0.0];
const SY: [f32; 4] = [0.0, 0.2, 0.2, -100.8];
const SZ: [f32; 4] = [-1.0, -1.5, -1.5, -1.0];
const SR2: [f32; 4] = [0.64, 0.36, 0.36, 10000.0];
const CR: [f32; 4] = [0.9, 0.25, 0.25, 0.85];
const CG: [f32; 4] = [0.25, 0.85, 0.45, 0.85];
const CB: [f32; 4] = [0.25, 0.4, 0.95, 0.85];
fn render(y0: usize, rows: &mut [u8], w: usize, h: usize) {
    let (inv_w, inv_h) = (1.0 / w as f32, 1.0 / h as f32);
    let aspect = w as f32 * inv_h;
    let (ox, oy, oz) = (0.0f32, 0.5f32, 2.5f32);
    let (lx, ly, lz) = (0.37139067f32, 0.74278135f32, 0.55708601f32);
    for (ri, row) in rows.chunks_exact_mut(w * 3).enumerate() {
        let py = y0 + ri;
        let v = (0.5 - py as f32 * inv_h) * 2.0;
        for px in 0..w {
            let u = (px as f32 * inv_w - 0.5) * aspect * 2.0;
            let (mut dx, mut dy, mut dz) = (u, v, -1.8f32);
            let il = 1.0 / (dx * dx + dy * dy + dz * dz).sqrt();
            dx *= il; dy *= il; dz *= il;
            let (mut t_min, mut hit) = (1e6f32, usize::MAX);
            for i in 0..4 {
                let (ocx, ocy, ocz) = (ox - SX[i], oy - SY[i], oz - SZ[i]);
                let b = 2.0 * (ocx * dx + ocy * dy + ocz * dz);
                let c = ocx * ocx + ocy * ocy + ocz * ocz - SR2[i];
                let disc = b * b - 4.0 * c;
                if disc > 0.0 {
                    let t = (-b - disc.sqrt()) * 0.5;
                    if t > 0.001 && t < t_min { t_min = t; hit = i; }
                }
            }
            let (mut r, mut g, mut bl);
            if hit == usize::MAX {
                let t = 0.5 * (dy + 1.0);
                r = (1.0 - t) + t * 0.4; g = (1.0 - t) + t * 0.7; bl = (1.0 - t) + t * 1.0;
            } else {
                let (hx, hy, hz) = (ox + dx * t_min, oy + dy * t_min, oz + dz * t_min);
                if hit == 3 {
                    if ((hx.floor() as i32 + hz.floor() as i32) & 1) == 0 { r = 0.85; g = 0.85; bl = 0.85; } else { r = 0.2; g = 0.2; bl = 0.25; }
                } else { r = CR[hit]; g = CG[hit]; bl = CB[hit]; }
                let (mut nx, mut ny, mut nz) = (hx - SX[hit], hy - SY[hit], hz - SZ[hit]);
                let ni = 1.0 / (nx * nx + ny * ny + nz * nz).sqrt();
                nx *= ni; ny *= ni; nz *= ni;
                let diff = (nx * lx + ny * ly + nz * lz).max(0.05);
                let dot = dx * nx + dy * ny + dz * nz;
                let (rx, ry, rz) = (dx - 2.0 * dot * nx, dy - 2.0 * dot * ny, dz - 2.0 * dot * nz);
                let s = (rx * lx + ry * ly + rz * lz).max(0.0);
                let s2 = s * s; let s4 = s2 * s2; let s8 = s4 * s4; let s16 = s8 * s8;
                let spec = s16 * s16 * 0.6;
                r = (r * diff + spec).min(1.0); g = (g * diff + spec).min(1.0); bl = (bl * diff + spec).min(1.0);
            }
            row[px * 3] = (r * 255.0) as u8; row[px * 3 + 1] = (g * 255.0) as u8; row[px * 3 + 2] = (bl * 255.0) as u8;
        }
    }
}
fn main() {
    let workers: usize = std::env::args().nth(1).map_or(8, |s| s.parse().unwrap());
    let (w, h) = (1920usize, 1080usize);
    let mut buf = vec![0u8; w * h * 3];
    let slice = h / workers;
    std::thread::scope(|s| {
        let mut rest = &mut buf[..];
        for k in 0..workers {
            let y0 = k * slice;
            let nrows = if k == workers - 1 { h - y0 } else { slice };
            let (mine, r) = rest.split_at_mut(nrows * w * 3); rest = r;
            s.spawn(move || render(y0, mine, w, h));
        }
    });
    let mut f = std::fs::File::create("render_rs.ppm").unwrap();
    write!(f, "P6\n{} {}\n255\n", w, h).unwrap();
    f.write_all(&buf).unwrap();
}
