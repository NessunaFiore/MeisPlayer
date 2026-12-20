mod matcher;
pub mod proxy;
mod resolver;
mod source;
mod sources;

pub use resolver::Resolver;
#[cfg(test)]
pub use source::Origin;
pub use source::Upstream;
