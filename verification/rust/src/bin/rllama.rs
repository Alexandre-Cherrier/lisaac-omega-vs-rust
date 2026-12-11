// Port of lllama (llama2.c checkpoint format, greedy decoding from BOS, single thread).
// matmul is safe Rust: 16 independent lanes + f32::mul_add, which LLVM turns into AVX2 FMA.
// usage: rllama model.bin tokenizer.bin steps
use std::io::Write;
use std::time::Instant;

fn matmul(xout: &mut [f32], x: &[f32], w: &[f32], n: usize) {
    for (o, wi) in xout.iter_mut().zip(w.chunks_exact(n)) {
        let mut acc = [0.0f32; 16];
        let (wc, xc) = (wi.chunks_exact(16), x.chunks_exact(16));
        let (wr, xr) = (wc.remainder(), xc.remainder());
        for (a, b) in wc.zip(xc) {
            for k in 0..16 { acc[k] = a[k].mul_add(b[k], acc[k]); }
        }
        let mut s: f32 = acc.iter().sum();
        for (a, b) in wr.iter().zip(xr) { s += a * b; }
        *o = s;
    }
}
fn rmsnorm(o: &mut [f32], x: &[f32], w: &[f32]) {
    let ss = 1.0 / (x.iter().map(|v| v * v).sum::<f32>() / x.len() as f32 + 1e-5).sqrt();
    for ((o, x), w) in o.iter_mut().zip(x).zip(w) { *o = w * (ss * x); }
}
fn softmax(x: &mut [f32]) {
    let m = x.iter().cloned().fold(x[0], f32::max);
    let mut sum = 0.0;
    for v in x.iter_mut() { *v = (*v - m).exp(); sum += *v; }
    let inv = 1.0 / sum;
    for v in x.iter_mut() { *v *= inv; }
}
fn main() {
    let a: Vec<String> = std::env::args().collect();
    let steps: usize = a[3].parse().unwrap();
    let raw = std::fs::read(&a[1]).unwrap();
    let cfg: Vec<i32> = raw[..28].chunks(4).map(|c| i32::from_le_bytes(c.try_into().unwrap())).collect();
    let (dim, hidden, nl, nh, nkv, vs0, seq) = (cfg[0] as usize, cfg[1] as usize, cfg[2] as usize, cfg[3] as usize, cfg[4] as usize, cfg[5], cfg[6] as usize);
    let shared = vs0 > 0; let vs = vs0.unsigned_abs() as usize;
    let wf: Vec<f32> = raw[28..].chunks_exact(4).map(|c| f32::from_le_bytes(c.try_into().unwrap())).collect();
    let hs = dim / nh; let kv_dim = dim * nkv / nh; let kv_mul = nh / nkv;
    let mut off = 0usize;
    let mut take = |n: usize| { let r = off..off + n; off += n; r };
    let emb = take(vs * dim); let rms_att = take(nl * dim); let wq = take(nl * dim * dim);
    let wk = take(nl * dim * kv_dim); let wv = take(nl * dim * kv_dim); let wo = take(nl * dim * dim);
    let rms_ffn = take(nl * dim); let w1 = take(nl * dim * hidden); let w2 = take(nl * hidden * dim);
    let w3 = take(nl * dim * hidden); let rms_fin = take(dim); take(seq * hs);
    let wcls = if shared { emb.clone() } else { take(vs * dim) };
    let (emb, rms_att, wq, wk, wv, wo, rms_ffn, w1, w2, w3, rms_fin, wcls) =
        (&wf[emb], &wf[rms_att], &wf[wq], &wf[wk], &wf[wv], &wf[wo], &wf[rms_ffn], &wf[w1], &wf[w2], &wf[w3], &wf[rms_fin], &wf[wcls]);
    // tokenizer
    let tb = std::fs::read(&a[2]).unwrap();
    let mut vocab: Vec<Vec<u8>> = Vec::with_capacity(vs);
    let mut p = 4;
    for _ in 0..vs { p += 4; let len = i32::from_le_bytes(tb[p..p + 4].try_into().unwrap()) as usize; p += 4; vocab.push(tb[p..p + len].to_vec()); p += len; }
    let (mut x, mut xb, mut xb2) = (vec![0f32; dim], vec![0f32; dim], vec![0f32; dim]);
    let (mut hb, mut hb2, mut q) = (vec![0f32; hidden], vec![0f32; hidden], vec![0f32; dim]);
    let mut att = vec![0f32; nh * seq]; let mut logits = vec![0f32; vs];
    let mut kc = vec![0f32; nl * seq * kv_dim]; let mut vc = vec![0f32; nl * seq * kv_dim];
    let mut out = std::io::stdout().lock();
    let (mut token, mut pos) = (1usize, 0usize);
    let steps = if steps == 0 || steps > seq { seq } else { steps };
    let t0 = Instant::now();
    while pos < steps {
        x.copy_from_slice(&emb[token * dim..(token + 1) * dim]);
        for l in 0..nl {
            rmsnorm(&mut xb, &x, &rms_att[l * dim..(l + 1) * dim]);
            let loff = l * seq * kv_dim;
            matmul(&mut q, &xb, &wq[l * dim * dim..(l + 1) * dim * dim], dim);
            let kr = loff + pos * kv_dim..loff + (pos + 1) * kv_dim;
            matmul(&mut kc[kr.clone()], &xb, &wk[l * dim * kv_dim..(l + 1) * dim * kv_dim], dim);
            matmul(&mut vc[kr.clone()], &xb, &wv[l * dim * kv_dim..(l + 1) * dim * kv_dim], dim);
            let k = &mut kc[kr];
            for i in (0..dim).step_by(2) {
                let hd = i % hs;
                let freq = 1.0 / 10000f32.powf(hd as f32 / hs as f32);
                let (fci, fcr) = (pos as f32 * freq).sin_cos();
                let (v0, v1) = (q[i], q[i + 1]); q[i] = v0 * fcr - v1 * fci; q[i + 1] = v0 * fci + v1 * fcr;
                if i < kv_dim { let (v0, v1) = (k[i], k[i + 1]); k[i] = v0 * fcr - v1 * fci; k[i + 1] = v0 * fci + v1 * fcr; }
            }
            for h in 0..nh {
                let qh = &q[h * hs..(h + 1) * hs];
                let at = &mut att[h * seq..h * seq + pos + 1];
                let ko = (h / kv_mul) * hs;
                for t in 0..=pos {
                    let kk = &kc[loff + t * kv_dim + ko..loff + t * kv_dim + ko + hs];
                    at[t] = qh.iter().zip(kk).map(|(a, b)| a * b).sum::<f32>() / (hs as f32).sqrt();
                }
                softmax(at);
                let xbh = &mut xb[h * hs..(h + 1) * hs];
                xbh.fill(0.0);
                for t in 0..=pos {
                    let vv = &vc[loff + t * kv_dim + ko..loff + t * kv_dim + ko + hs];
                    let a = at[t];
                    for (o, v) in xbh.iter_mut().zip(vv) { *o += a * v; }
                }
            }
            matmul(&mut xb2, &xb, &wo[l * dim * dim..(l + 1) * dim * dim], dim);
            for (a, b) in x.iter_mut().zip(&xb2) { *a += b; }
            rmsnorm(&mut xb, &x, &rms_ffn[l * dim..(l + 1) * dim]);
            matmul(&mut hb, &xb, &w1[l * dim * hidden..(l + 1) * dim * hidden], dim);
            matmul(&mut hb2, &xb, &w3[l * dim * hidden..(l + 1) * dim * hidden], dim);
            for (a, b) in hb.iter_mut().zip(&hb2) { let v = *a; *a = v * (1.0 / (1.0 + (-v).exp())) * b; }
            matmul(&mut xb, &hb, &w2[l * hidden * dim..(l + 1) * hidden * dim], hidden);
            for (a, b) in x.iter_mut().zip(&xb) { *a += b; }
        }
        let xc = x.clone();
        rmsnorm(&mut x, &xc, rms_fin);
        matmul(&mut logits, &x, wcls, dim);
        let mut next = 0; let mut best = logits[0];
        for (i, &v) in logits.iter().enumerate().skip(1) { if v > best { best = v; next = i; } }
        if next == 1 { break; }
        let piece = &vocab[next];
        if piece.starts_with(b"<0x") && piece.len() == 6 {
            if let Ok(b) = u8::from_str_radix(std::str::from_utf8(&piece[3..5]).unwrap(), 16) { out.write_all(&[b]).unwrap(); }
        } else { out.write_all(piece).unwrap(); }
        token = next; pos += 1;
    }
    let dt = t0.elapsed().as_secs_f64();
    writeln!(out, "\n\n--- rllama (Rust) ---\nGenerated {} tokens in {:.2} ms -> {:.2} tokens/sec", pos, dt * 1e3, pos as f64 / dt).unwrap();
}
