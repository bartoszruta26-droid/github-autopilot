//! Experimental trusted-call ABI. Pure kernel in safe Rust.
#![deny(unsafe_op_in_unsafe_fn)]
mod core;
pub use crate::core::{canonicalize_frame,canonicalize_with_reuse,MAGIC,MAX_INPUT};

#[no_mangle]
pub extern "C" fn apnc_abi_version() -> u32 { 1 }

// Caller owns valid, disjoint input/output storage for the duration of this
// synchronous call. Length pointer is aligned, writable and non-overlapping.
// No pointer is retained. The API cannot verify provenance of raw pointers.
#[no_mangle]
pub unsafe extern "C" fn apnc_canonicalize(
    input: *const u8, len: usize, output: *mut u8, capacity: usize,
    written: *mut usize, reuse: u32
) -> i32 {
    if written.is_null() || !written.is_aligned() { return 3; }
    // SAFETY: ABI caller guarantees valid length storage.
    unsafe { written.write(0) };
    if input.is_null() || output.is_null() || len > MAX_INPUT || capacity > MAX_INPUT
        || reuse > 1 { return 3; }
    // SAFETY: caller provides readable storage of len bytes and disjoint output.
    let bytes = unsafe { std::slice::from_raw_parts(input,len) };
    match std::panic::catch_unwind(|| canonicalize_with_reuse(bytes,reuse==1)) {
        Ok(Ok(value)) => {
            if value.len() > capacity { return 4; }
            // SAFETY: capacity checked; source allocation disjoint from caller.
            unsafe { std::ptr::copy_nonoverlapping(value.as_ptr(),output,value.len());
                     written.write(value.len()); }
            0
        }
        Ok(Err(())) => 2,
        Err(_) => 3,
    }
}

#[cfg(target_arch="wasm32")]
mod wasm;
