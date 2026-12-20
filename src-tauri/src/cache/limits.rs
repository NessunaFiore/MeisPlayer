pub const DEFAULT_LIMIT_MB: u32 = 512;
const MIN_LIMIT_MB: u32 = 100;
/// Tope fijo: la caché nunca supera 2 GB.
const MAX_LIMIT_MB: u32 = 2048;

pub fn clamp_limit_mb(value: u32) -> u32 {
    value.clamp(MIN_LIMIT_MB, MAX_LIMIT_MB)
}
