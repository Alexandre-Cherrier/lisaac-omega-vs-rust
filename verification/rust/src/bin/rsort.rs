// Port of lsort: same xorshift data, same timing window (after data generation).
// rsort std   -> slice::sort_unstable, 1 thread (what the README compares against)
// rsort radix -> the exact same MSB(3 bits) + 8-thread LSD 10/10/9 radix as lsort
use std::time::Instant;

fn radix_bucket(src: &mut [u32], tmp: &mut [u32]) {
    let n = src.len();
    if n <= 1 { return; }
    let (mut c0, mut c1, mut c2) = ([0u32; 1024], [0u32; 1024], [0u32; 512]);
    for &v in src.iter() {
        c0[(v & 1023) as usize] += 1;
        c1[((v >> 10) & 1023) as usize] += 1;
        c2[((v >> 20) & 511) as usize] += 1;
    }
    let (mut s0, mut s1, mut s2) = (0u32, 0u32, 0u32);
    for i in 0..1024 {
        let t0 = c0[i]; c0[i] = s0; s0 += t0;
        let t1 = c1[i]; c1[i] = s1; s1 += t1;
    }
    for i in 0..512 { let t2 = c2[i]; c2[i] = s2; s2 += t2; }
    for &v in src.iter() { let b = &mut c0[(v & 1023) as usize]; tmp[*b as usize] = v; *b += 1; }
    for &v in tmp.iter() { let b = &mut c1[((v >> 10) & 1023) as usize]; src[*b as usize] = v; *b += 1; }
    for &v in src.iter() { let b = &mut c2[((v >> 20) & 511) as usize]; tmp[*b as usize] = v; *b += 1; }
    src.copy_from_slice(tmp);
}

fn main() {
    let mode = std::env::args().nth(1).unwrap_or("std".into());
    let n = 10_000_000usize;
    let mut src = vec![0u32; n];
    let mut rng: u64 = 0x123456789ABCDEF0;
    for x in src.iter_mut() {
        rng ^= rng >> 12; rng ^= rng << 25; rng ^= rng >> 27;
        *x = (rng.wrapping_mul(0x2545F4914F6CDD1D) >> 32) as u32;
    }
    let mut dst = vec![0u32; n];
    let mut tmp = vec![0u32; n];
    let t0;
    if mode == "std" {
        dst.copy_from_slice(&src);
        t0 = Instant::now();
        dst.sort_unstable();
    } else {
        t0 = Instant::now();
        let mut counts = [0usize; 8];
        for &v in &src { counts[(v >> 29) as usize] += 1; }
        let mut cur = [0usize; 8];
        let mut acc = 0;
        for b in 0..8 { cur[b] = acc; acc += counts[b]; }
        for &v in &src { let c = &mut cur[(v >> 29) as usize]; dst[*c] = v; *c += 1; }
        std::thread::scope(|s| {
            let (mut d, mut t) = (&mut dst[..], &mut tmp[..]);
            for b in 0..8 {
                let (db, dr) = d.split_at_mut(counts[b]);
                let (tb, tr) = t.split_at_mut(counts[b]);
                d = dr; t = tr;
                s.spawn(move || radix_bucket(db, tb));
            }
        });
    }
    let dt = t0.elapsed().as_secs_f64();
    let ok = dst.windows(2).all(|w| w[0] <= w[1]);
    println!("rust {}: {:.2} ms ({:.1} M/s) verified={}", mode, dt * 1e3, n as f64 / dt / 1e6, if ok { "OK" } else { "FAIL" });
}
