//! Experimental single-threaded wasm32-unknown-unknown fixed-buffer interface.
//! No imports, host I/O, authorization, shared memory or raw caller pointers.
//! The host owns the instance and must never mutate memory during a call.
use crate::{canonicalize_with_reuse, MAX_INPUT};

static mut INPUT: [u8;MAX_INPUT]=[0;MAX_INPUT];
static mut OUTPUT: [u8;MAX_INPUT]=[0;MAX_INPUT];

#[no_mangle]
pub extern "C" fn apnc_wasm_input_ptr()->usize {
    std::ptr::addr_of_mut!(INPUT).cast::<u8>() as usize
}
#[no_mangle]
pub extern "C" fn apnc_wasm_output_ptr()->usize {
    std::ptr::addr_of_mut!(OUTPUT).cast::<u8>() as usize
}
#[no_mangle]
pub extern "C" fn apnc_wasm_capacity()->usize { MAX_INPUT }

#[no_mangle]
pub extern "C" fn apnc_wasm_run(len:usize,reuse:u32)->i32 {
    if len>MAX_INPUT || reuse>1 {return -3;}
    // SAFETY: single-threaded wasm instance, fixed disjoint buffers, bounded len.
    // No imported callbacks or reentrant calls during execution.
    let input=unsafe {std::slice::from_raw_parts(std::ptr::addr_of!(INPUT).cast::<u8>(),len)};
    match canonicalize_with_reuse(input,reuse==1) {
        Ok(value) if value.len()<=MAX_INPUT => {
            unsafe {std::ptr::copy_nonoverlapping(value.as_ptr(),std::ptr::addr_of_mut!(OUTPUT).cast::<u8>(),value.len())};
            value.len() as i32
        }
        Ok(_) => -3,
        Err(()) => -2,
    }
}
