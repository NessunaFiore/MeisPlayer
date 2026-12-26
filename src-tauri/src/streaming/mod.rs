mod direct;
mod matcher;
mod player_response;
pub mod proxy;
mod resolver;
mod similar;
mod source;
mod sources;

pub use matcher::{rank, Candidate};
pub use resolver::Resolver;
pub use similar::Similar;
#[cfg(test)]
pub use source::Origin;
pub use source::Upstream;
