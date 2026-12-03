//! Shared code for the ferriscad workspace.

/// The version of the ferriscad workspace.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

pub mod digikey;
pub mod storage;
