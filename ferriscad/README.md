# FerrisCAD

This Cargo workspace has four crates:

- `ferriscad` supplies the Slint desktop application.
- `ferriscad-cli` supplies the `ferriscad-cli` command.
- `ferriscad-core` contains shared code.
- `ferriscad-mcp` supplies an MCP server.

Run `cargo run -p ferriscad` to start the desktop application.
Run `cargo run -p ferriscad-cli -- --help` for CLI help.
The minimum supported Rust version is 1.95.

Slint has separate license terms. Examine the [Slint license](https://slint.dev/pricing.html) before distribution.

## License

FerrisCAD is licensed under the GNU Affero General Public License, version 3 only.
See [LICENSE](LICENSE). This license applies to the FerrisCAD workspace.
Slint and other dependencies have their own license terms.

## DigiKey product data

Set `DIGIKEY_CLIENT_ID` and `DIGIKEY_CLIENT_SECRET` in the environment.
Set `DIGIKEY_SANDBOX=1` to use the DigiKey sandbox.
Run `cargo run -p ferriscad-cli -- digikey PART_NUMBER` for product data.
The desktop application has a field for the part number.
Run `cargo run -p ferriscad-mcp` to start the MCP server on standard input and output.
The MCP tool `digikey_product_details` accepts a `part_number` string.
The API returns JSON. DigiKey terms apply to the data.
See the [DigiKey API documentation](https://developer.digikey.com/documentation).

## Local files

FerrisCAD uses `~/.ferriscad/config.toml` for configuration.
The file has `common`, `gui`, `cli`, and `mcp` sections.
FerrisCAD makes the directory and config file when a client starts.

The optional cache uses `~/.ferriscad/cache.sqlite3`.
It stores only product identity, URL, description, and manufacturer data.
The default maximum age is 86400 seconds (24 hours). The next cache operation removes expired records.
The default maximum is 500 records.
Set `digikey_cache_ttl_seconds` and `digikey_cache_max_records` in `[common]` to change these limits.
Both values must be positive integers.
Sandbox and production records are separate. Prices and stock are not stored.
A live product request always goes to DigiKey for the full response.
Search the local cache with `ferriscad-cli search-cache TERM`, the desktop button, or the MCP tool `digikey_search_cache`.
Cache results include the time of the API response and do not contain live prices or stock.

The cache is enabled by default. Set `digikey_cache = false` in `[common]` to disable it.
See [DigiKey's API agreement, section 5.1](https://developer.digikey.com/api-user-agreement).
Delete `cache.sqlite3` to remove all cached records.
