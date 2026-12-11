// Port of ljson (same recursive validator/counter, same AVX2 string scan, 64-byte zero padding).
// rjson file          -> same work as ljson (counts only, no DOM)
// rjson file serde    -> real parse into serde_json::Value (what json.load does)
// rjson file scalar   -> same validator, strings scanned byte by byte (no intrinsics), like pjson
use std::arch::x86_64::*;
#[derive(Default)] struct St { obj: usize, arr: usize, str_: usize, num: usize }
struct P<'a> { b: &'a [u8], st: St, scalar: bool }
impl<'a> P<'a> {
    #[inline] fn ws(&self, mut p: usize) -> usize { while matches!(self.b[p], b' ' | b'\n' | b'\r' | b'\t') { p += 1; } p }
    #[inline] fn string(&mut self, mut p: usize) -> Option<usize> {
        p += 1;
        if self.scalar {
            // Byte by byte, like the pure-Lisaac pjson (no SIMD intrinsics).
            loop {
                // Skip the ordinary bytes, then look at the one which stops (same loop as pjson).
                while !matches!(self.b[p], b'"' | b'\\' | 0) { p += 1; }
                match self.b[p] { b'"' => { self.st.str_ += 1; return Some(p + 1); } 0 => return None, _ => p += 2 }
            }
        }
        unsafe {
            let (q, bs, z) = (_mm256_set1_epi8(b'"' as i8), _mm256_set1_epi8(b'\\' as i8), _mm256_setzero_si256());
            loop {
                let c = _mm256_loadu_si256(self.b.as_ptr().add(p) as *const __m256i);
                let m = _mm256_movemask_epi8(_mm256_or_si256(_mm256_cmpeq_epi8(c, q),
                         _mm256_or_si256(_mm256_cmpeq_epi8(c, bs), _mm256_cmpeq_epi8(c, z)))) as u32;
                if m != 0 {
                    p += m.trailing_zeros() as usize;
                    match self.b[p] { b'"' => { self.st.str_ += 1; return Some(p + 1); } 0 => return None, _ => { p += 2; continue; } }
                }
                p += 32;
            }
        }
    }
    #[inline] fn number(&mut self, mut p: usize) -> Option<usize> {
        let s = p; let b = self.b;
        if b[p] == b'-' { p += 1; }
        while b[p].is_ascii_digit() { p += 1; }
        if b[p] == b'.' { p += 1; while b[p].is_ascii_digit() { p += 1; } }
        if b[p] == b'e' || b[p] == b'E' { p += 1; if b[p] == b'+' || b[p] == b'-' { p += 1; } while b[p].is_ascii_digit() { p += 1; } }
        if p == s { return None; }
        self.st.num += 1; Some(p)
    }
    fn object(&mut self, mut p: usize) -> Option<usize> {
        p += 1; self.st.obj += 1; p = self.ws(p);
        if self.b[p] == b'}' { return Some(p + 1); }
        loop {
            p = self.ws(p);
            if self.b[p] != b'"' { return None; }
            p = self.string(p)?; p = self.ws(p);
            if self.b[p] != b':' { return None; }
            p = self.value(p + 1)?; p = self.ws(p);
            match self.b[p] { b',' => p += 1, b'}' => return Some(p + 1), _ => return None }
        }
    }
    fn array(&mut self, mut p: usize) -> Option<usize> {
        p += 1; self.st.arr += 1; p = self.ws(p);
        if self.b[p] == b']' { return Some(p + 1); }
        loop {
            p = self.value(p)?; p = self.ws(p);
            match self.b[p] { b',' => p += 1, b']' => return Some(p + 1), _ => return None }
        }
    }
    fn value(&mut self, p: usize) -> Option<usize> {
        let p = self.ws(p);
        match self.b[p] {
            b'{' => self.object(p), b'[' => self.array(p), b'"' => self.string(p),
            b't' if self.b[p..].starts_with(b"true") => Some(p + 4),
            b'f' if self.b[p..].starts_with(b"false") => Some(p + 5),
            b'n' if self.b[p..].starts_with(b"null") => Some(p + 4),
            _ => self.number(p),
        }
    }
}
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let mut buf = std::fs::read(&a[1]).unwrap();
    if a.get(2).map(|s| s.as_str()) == Some("serde") {
        let v: serde_json::Value = serde_json::from_slice(&buf).unwrap();
        println!("serde_json: {} top-level items", v.as_array().map_or(0, |x| x.len()));
        return;
    }
    buf.extend_from_slice(&[0u8; 64]);
    let scalar = a.get(2).map(|s| s.as_str()) == Some("scalar");
    let mut p = P { b: &buf, st: St::default(), scalar };
    if p.value(0).is_some() {
        let s = &p.st;
        println!("Valid JSON | objects: {}, arrays: {}, strings: {}, numbers: {}", s.obj, s.arr, s.str_, s.num);
    } else { println!("Invalid JSON"); std::process::exit(1); }
}
