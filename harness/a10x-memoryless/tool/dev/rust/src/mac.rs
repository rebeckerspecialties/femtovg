//! Mac driver: the same entry point as the device app, outputs under FVG_OUT (default .).
fn main() {
    let res = std::env::var("FVG_RES").unwrap_or_else(|_| ".".into());
    let out = std::env::var("FVG_OUT").unwrap_or_else(|_| ".".into());
    std::process::exit(fvg_dev::run(&res, &out));
}
