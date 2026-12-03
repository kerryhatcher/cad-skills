//! Local configuration and product cache.

use rusqlite::{Connection, params};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{
    fs::{self, OpenOptions},
    io::{self, Write},
    path::{Path, PathBuf},
    time::Duration,
};

const DEFAULT_CONFIG: &str = "[common]\n# Enable the DigiKey cache. Default: true.\ndigikey_cache = true\n\n# Set the maximum age of a cache record, in seconds. Default: 86400.\ndigikey_cache_ttl_seconds = 86400\n\n# Set the maximum number of cache records. Default: 500.\ndigikey_cache_max_records = 500\n\n[gui]\n\n[cli]\n\n[mcp]\n";
const TTL_SECONDS: i64 = 86_400;
const MAX_ROWS: i64 = 500;

/// Configuration for the workspace.
#[derive(Debug, Default, Deserialize)]
#[serde(default)]
pub struct Config {
    /// Settings used by all clients.
    pub common: Common,
    /// Settings for the desktop application.
    pub gui: toml::Table,
    /// Settings for the CLI.
    pub cli: toml::Table,
    /// Settings for the MCP server.
    pub mcp: toml::Table,
}

/// Settings used by all clients.
#[derive(Debug, Deserialize)]
#[serde(default)]
pub struct Common {
    /// Let the application store limited `DigiKey` product data.
    pub digikey_cache: bool,
    /// The maximum age of a cache record, in seconds.
    pub digikey_cache_ttl_seconds: i64,
    /// The maximum number of cache records.
    pub digikey_cache_max_records: i64,
}

impl Default for Common {
    fn default() -> Self {
        Self {
            digikey_cache: true,
            digikey_cache_ttl_seconds: TTL_SECONDS,
            digikey_cache_max_records: MAX_ROWS,
        }
    }
}

/// A limited product record from `DigiKey`.
#[derive(Debug, Serialize)]
pub struct CachedProduct {
    /// The source of the product data.
    pub source: &'static str,
    /// The part number used in the request.
    pub query: String,
    /// The manufacturer part number.
    pub part_number: String,
    /// The product URL.
    pub url: String,
    /// The product name.
    pub name: String,
    /// The product description.
    pub description: String,
    /// The manufacturer name.
    pub manufacturer: String,
    /// The time of the API response, in Unix seconds.
    pub fetched_at: i64,
}

/// Find the `FerrisCAD` directory in the user's home directory.
///
/// # Errors
/// Returns an error if the home directory is not available.
pub fn home() -> Result<PathBuf, String> {
    directories::BaseDirs::new()
        .map(|d| d.home_dir().join(".ferriscad"))
        .ok_or_else(|| "Cannot find the home directory.".into())
}

/// Make the local directory and config file if necessary, then read the config.
///
/// # Errors
/// Returns an error if the files cannot be read or written, or the config is invalid.
pub fn initialize() -> Result<Config, String> {
    initialize_at(&home()?)
}

fn initialize_at(dir: &Path) -> Result<Config, String> {
    fs::create_dir_all(dir).map_err(|e| format!("Cannot make the FerrisCAD directory: {e}"))?;
    let path = dir.join("config.toml");
    match OpenOptions::new().write(true).create_new(true).open(&path) {
        Ok(mut file) => file
            .write_all(DEFAULT_CONFIG.as_bytes())
            .map_err(|e| format!("Cannot write the config file: {e}"))?,
        Err(e) if e.kind() == io::ErrorKind::AlreadyExists => {}
        Err(e) => return Err(format!("Cannot make the config file: {e}")),
    }
    let text = fs::read_to_string(path).map_err(|e| format!("Cannot read the config file: {e}"))?;
    let config: Config =
        toml::from_str(&text).map_err(|e| format!("The config file is invalid: {e}"))?;
    if config.common.digikey_cache_ttl_seconds <= 0 || config.common.digikey_cache_max_records <= 0
    {
        return Err(
            "Set the cache age and record limit to positive integers in config.toml.".into(),
        );
    }
    database(dir)?;
    Ok(config)
}

fn database(dir: &Path) -> Result<Connection, String> {
    let db = Connection::open(dir.join("cache.sqlite3"))
        .map_err(|e| format!("Cannot open the cache: {e}"))?;
    db.busy_timeout(Duration::from_secs(5))
        .map_err(|e| format!("Cannot set the cache timeout: {e}"))?;
    db.execute_batch("CREATE TABLE IF NOT EXISTS digikey_products (environment TEXT NOT NULL, query TEXT NOT NULL, part_number TEXT NOT NULL, url TEXT NOT NULL, name TEXT NOT NULL, description TEXT NOT NULL, manufacturer TEXT NOT NULL, fetched_at INTEGER NOT NULL, PRIMARY KEY(environment, query));")
        .map_err(|e| format!("Cannot make the cache table: {e}"))?;
    Ok(db)
}

fn text(value: &Value, pointer: &str) -> String {
    value
        .pointer(pointer)
        .and_then(Value::as_str)
        .unwrap_or_default()
        .to_owned()
}

pub(crate) fn store_product(query: &str, sandbox: bool, value: &Value) -> Result<(), String> {
    let dir = home()?;
    let config = initialize_at(&dir)?.common;
    if !config.digikey_cache {
        return Ok(());
    }
    store_at(&dir, query, sandbox, value, &config)
}

fn store_at(
    dir: &Path,
    query: &str,
    sandbox: bool,
    value: &Value,
    config: &Common,
) -> Result<(), String> {
    let product = &value["Product"];
    if !product.is_object() {
        return Err("DigiKey returned no product record.".into());
    }
    let mut db = database(dir)?;
    let tx = db.transaction().map_err(|e| e.to_string())?;
    tx.execute(
        "DELETE FROM digikey_products WHERE fetched_at < unixepoch() - ?1",
        [config.digikey_cache_ttl_seconds],
    )
    .map_err(|e| e.to_string())?;
    tx.execute(
        "INSERT OR REPLACE INTO digikey_products VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, unixepoch())",
        params![
            if sandbox { "sandbox" } else { "production" },
            query,
            text(product, "/ManufacturerProductNumber"),
            text(product, "/ProductUrl"),
            text(product, "/Description/ProductDescription"),
            text(product, "/Description/DetailedDescription"),
            text(product, "/Manufacturer/Name")
        ],
    )
    .map_err(|e| e.to_string())?;
    tx.execute("DELETE FROM digikey_products WHERE rowid IN (SELECT rowid FROM digikey_products ORDER BY fetched_at DESC, rowid DESC LIMIT -1 OFFSET ?1)", [config.digikey_cache_max_records]).map_err(|e| e.to_string())?;
    tx.commit().map_err(|e| e.to_string())
}

/// Search the limited local `DigiKey` cache.
///
/// # Errors
/// Returns an error if the cache is disabled or cannot be read.
pub fn search_products(term: &str) -> Result<Vec<CachedProduct>, String> {
    if term.trim().is_empty() {
        return Err("Enter a search term.".into());
    }
    let dir = home()?;
    let config = initialize_at(&dir)?.common;
    if !config.digikey_cache {
        return Err("The DigiKey cache is disabled in config.toml.".into());
    }
    search_at(
        &dir,
        term,
        std::env::var("DIGIKEY_SANDBOX").as_deref() == Ok("1"),
        &config,
    )
}

fn search_at(
    dir: &Path,
    term: &str,
    sandbox: bool,
    config: &Common,
) -> Result<Vec<CachedProduct>, String> {
    let db = database(dir)?;
    db.execute(
        "DELETE FROM digikey_products WHERE fetched_at < unixepoch() - ?1",
        [config.digikey_cache_ttl_seconds],
    )
    .map_err(|e| e.to_string())?;
    db.execute("DELETE FROM digikey_products WHERE rowid IN (SELECT rowid FROM digikey_products ORDER BY fetched_at DESC, rowid DESC LIMIT -1 OFFSET ?1)", [config.digikey_cache_max_records]).map_err(|e| e.to_string())?;
    let mut statement = db.prepare("SELECT query, part_number, url, name, description, manufacturer, fetched_at FROM digikey_products WHERE environment = ?1 AND (instr(lower(query), lower(?2)) > 0 OR instr(lower(part_number), lower(?2)) > 0 OR instr(lower(name), lower(?2)) > 0 OR instr(lower(description), lower(?2)) > 0 OR instr(lower(manufacturer), lower(?2)) > 0) ORDER BY fetched_at DESC LIMIT 50").map_err(|e| e.to_string())?;
    let rows = statement
        .query_map(
            params![if sandbox { "sandbox" } else { "production" }, term],
            |row| {
                Ok(CachedProduct {
                    source: "DigiKey",
                    query: row.get(0)?,
                    part_number: row.get(1)?,
                    url: row.get(2)?,
                    name: row.get(3)?,
                    description: row.get(4)?,
                    manufacturer: row.get(5)?,
                    fetched_at: row.get(6)?,
                })
            },
        )
        .map_err(|e| e.to_string())?;
    rows.collect::<Result<Vec<_>, _>>()
        .map_err(|e| e.to_string())
}

/// Search the cache and return JSON for a client.
///
/// # Errors
/// Returns an error if the cache cannot be searched or the JSON cannot be made.
pub fn search_products_json(term: &str) -> Result<String, String> {
    serde_json::to_string(&search_products(term)?)
        .map_err(|e| format!("Cannot make the cache response: {e}"))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn config_and_cache() {
        let dir = std::env::temp_dir().join(format!(
            "ferriscad-test-{}-{:?}",
            std::process::id(),
            std::thread::current().id()
        ));
        fs::create_dir_all(&dir).unwrap();
        assert!(initialize_at(&dir).unwrap().common.digikey_cache);
        let disabled: Config = toml::from_str("[common]\ndigikey_cache = false").unwrap();
        assert!(!disabled.common.digikey_cache);
        assert_eq!(disabled.common.digikey_cache_ttl_seconds, 86_400);
        assert_eq!(disabled.common.digikey_cache_max_records, 500);
        let value = serde_json::json!({"Product": {"ManufacturerProductNumber":"ABC", "ProductUrl":"https://example.test", "Description":{"ProductDescription":"Capacitor", "DetailedDescription":"10 uF"}, "Manufacturer":{"Name":"Maker"}, "UnitPrice":99}});
        let config = Common::default();
        store_at(&dir, "SKU", false, &value, &config).unwrap();
        assert_eq!(
            search_at(&dir, "capac", false, &config).unwrap()[0].part_number,
            "ABC"
        );
        assert!(search_at(&dir, "capac", true, &config).unwrap().is_empty());
        let db = database(&dir).unwrap();
        db.execute("UPDATE digikey_products SET fetched_at = 0", [])
            .unwrap();
        assert!(search_at(&dir, "capac", false, &config).unwrap().is_empty());
        drop(db);
        let limits = Common {
            digikey_cache: true,
            digikey_cache_ttl_seconds: 60,
            digikey_cache_max_records: 1,
        };
        store_at(&dir, "first", false, &value, &limits).unwrap();
        store_at(&dir, "second", false, &value, &limits).unwrap();
        let rows = search_at(&dir, "capac", false, &limits).unwrap();
        assert_eq!(rows.len(), 1);
        assert_eq!(rows[0].query, "second");
        let db = database(&dir).unwrap();
        db.execute(
            "UPDATE digikey_products SET fetched_at = unixepoch() - 61",
            [],
        )
        .unwrap();
        assert!(search_at(&dir, "capac", false, &limits).unwrap().is_empty());
        drop(db);
        fs::write(
            dir.join("config.toml"),
            "[common]\ndigikey_cache_max_records = 0\n",
        )
        .unwrap();
        assert!(initialize_at(&dir).is_err());
        fs::remove_dir_all(dir).unwrap();
    }
}
