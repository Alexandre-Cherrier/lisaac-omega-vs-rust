// Port of lcsv: read whole file, skip header, split into W slices at '\n',
// each thread sums column `col` with the same hand-rolled float parser (memchr scanning).
// usage: rcsv file col [workers] [plain]   (plain: byte loops like pcsv, no memchr)
fn process(buf: &[u8], col: usize) -> (usize, f64) {
    let (mut rows, mut sum) = (0usize, 0.0f64);
    let mut p = 0usize;
    while p < buf.len() {
        let nl = memchr::memchr(b'\n', &buf[p..]).map(|x| p + x);
        let line = &buf[p..nl.unwrap_or(buf.len())];
        p = nl.map_or(buf.len(), |x| x + 1);
        let mut cur = line;
        let mut c = 0;
        while c < col {
            match memchr::memchr(b',', cur) { Some(p) => { cur = &cur[p + 1..]; c += 1; } None => { cur = &[]; break; } }
        }
        if c == col && !cur.is_empty() {
            let (mut val, mut sign, mut i) = (0.0f64, 1.0f64, 0usize);
            if cur[0] == b'-' { sign = -1.0; i = 1; }
            while i < cur.len() && cur[i].is_ascii_digit() { val = val * 10.0 + (cur[i] - b'0') as f64; i += 1; }
            if i < cur.len() && cur[i] == b'.' {
                i += 1; let mut frac = 0.1;
                while i < cur.len() && cur[i].is_ascii_digit() { val += (cur[i] - b'0') as f64 * frac; frac *= 0.1; i += 1; }
            }
            sum += sign * val;
        }
        rows += 1;
    }
    (rows, sum)
}
// Same byte-by-byte loops as the pure-Lisaac pcsv (no memchr).
fn process_plain(buf: &[u8], col: usize) -> (usize, f64) {
    let (mut rows, mut sum) = (0usize, 0.0f64);
    let e = buf.len();
    let mut p = 0usize;
    while p < e {
        let mut c = 0;
        while c < col && p < e && buf[p] != b'\n' {
            if buf[p] == b',' { c += 1; }
            p += 1;
        }
        if c == col && p < e && buf[p] != b'\n' {
            let (mut val, mut sign) = (0.0f64, 1.0f64);
            if buf[p] == b'-' { sign = -1.0; p += 1; }
            while p < e && buf[p].is_ascii_digit() { val = val * 10.0 + (buf[p] - b'0') as f64; p += 1; }
            if p < e && buf[p] == b'.' {
                p += 1;
                let mut frac = 0.1;
                while p < e && buf[p].is_ascii_digit() { val += (buf[p] - b'0') as f64 * frac; frac *= 0.1; p += 1; }
            }
            sum += sign * val;
        }
        while p < e && buf[p] != b'\n' { p += 1; }
        p += 1;
        rows += 1;
    }
    (rows, sum)
}
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let col: usize = a[2].parse().unwrap();
    let workers: usize = a.get(3).map_or(8, |w| w.parse().unwrap());
    let plain = a.get(4).map(|s| s.as_str()) == Some("plain");
    let buf = std::fs::read(&a[1]).unwrap();
    let start = memchr::memchr(b'\n', &buf).map_or(buf.len(), |p| p + 1);
    let body = &buf[start..];
    let slice = body.len() / workers;
    let mut parts = Vec::new();
    let mut s0 = 0;
    for k in 0..workers {
        let s1 = if k == workers - 1 { body.len() } else {
            memchr::memchr(b'\n', &body[s0 + slice..]).map_or(body.len(), |p| s0 + slice + p + 1)
        };
        parts.push(&body[s0..s1]); s0 = s1;
    }
    let (rows, sum) = std::thread::scope(|s| {
        let hs: Vec<_> = parts.iter().map(|p| s.spawn(move || if plain { process_plain(p, col) } else { process(p, col) })).collect();
        hs.into_iter().map(|h| h.join().unwrap()).fold((0, 0.0), |(r, s), (r2, s2)| (r + r2, s + s2))
    });
    println!("Rows: {} | Sum: {:.4}", rows, sum);
}
