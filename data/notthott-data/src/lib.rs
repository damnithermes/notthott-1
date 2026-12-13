//! The notthott data engine.
//!
//! Provenance is a type, not a convention: a value that cannot name its
//! source and its age does not become an answer. This skeleton carries the
//! shape the Rust spike validated; the importer lands here with its card.

/// A value that carries where it came from and when it was observed.
///
/// The seam contract (`docs/decisions/2026-12-13-read-model-seam-contract.md`)
/// governs every read of the databases: row age comes from the row's own
/// `built_at`, never from database metadata, and a source is a name, not a
/// vibe.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Provenanced<T> {
    pub value: T,
    pub source: Source,
    pub built_at: Age,
}

/// Where a value came from. Closed set: new sources are a schema change,
/// not a string.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Source {
    /// The Forever server's own database dump.
    ForeverDump,
    /// The pinned client build's DB2 tables.
    ClientDb2,
    /// The Blizzard Forever API namespace (cross-check only — older build).
    ForeverApi,
}

/// When the source was built, as the source itself recorded it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Age(pub String);

#[cfg(test)]
mod tests {
    use super::*;

    /// The skeleton test: a provenanced value round-trips, and the type
    /// makes an unsourced value unrepresentable.
    #[test]
    fn a_value_cannot_exist_without_provenance() {
        let v = Provenanced {
            value: 13349u32,
            source: Source::ForeverDump,
            built_at: Age("2026-12-13T00:00:00+00:00".to_string()),
        };
        assert_eq!(v.value, 13349);
        assert_eq!(v.source, Source::ForeverDump);
    }

    #[test]
    fn sources_are_a_closed_set() {
        // Compiles only because every branch is named; adding a source is a
        // schema change this test will greet.
        for s in [Source::ForeverDump, Source::ClientDb2, Source::ForeverApi] {
            match s {
                Source::ForeverDump | Source::ClientDb2 | Source::ForeverApi => {}
            }
        }
    }
}
