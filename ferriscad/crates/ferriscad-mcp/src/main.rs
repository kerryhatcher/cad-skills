#![expect(
    clippy::unused_async_trait_impl,
    reason = "The MCP macro generates the handler."
)]

use rmcp::{
    ServiceExt,
    handler::server::wrapper::Parameters,
    model::{CallToolResult, ContentBlock},
    schemars, tool, tool_router,
    transport::stdio,
};

#[derive(Debug, serde::Deserialize, schemars::JsonSchema)]
struct ProductRequest {
    /// The manufacturer or `DigiKey` part number.
    part_number: String,
}

#[derive(Clone)]
struct FerrisCad;

#[tool_router(server_handler)]
impl FerrisCad {
    #[tool(description = "Get DigiKey product data for a part number.")]
    async fn digikey_product_details(
        &self,
        Parameters(request): Parameters<ProductRequest>,
    ) -> CallToolResult {
        match tokio::task::spawn_blocking(move || {
            ferriscad_core::digikey::product_details(&request.part_number)
        })
        .await
        {
            Ok(Ok(data)) => CallToolResult::success(vec![ContentBlock::text(data.to_string())]),
            Ok(Err(error)) => CallToolResult::error(vec![ContentBlock::text(error.to_string())]),
            Err(_) => CallToolResult::error(vec![ContentBlock::text("The DigiKey task failed.")]),
        }
    }
    #[tool(description = "Search the local DigiKey product cache.")]
    async fn digikey_search_cache(
        &self,
        Parameters(request): Parameters<ProductRequest>,
    ) -> CallToolResult {
        match tokio::task::spawn_blocking(move || {
            ferriscad_core::storage::search_products_json(&request.part_number)
        })
        .await
        {
            Ok(Ok(data)) => CallToolResult::success(vec![ContentBlock::text(data)]),
            Ok(Err(error)) => CallToolResult::error(vec![ContentBlock::text(error)]),
            Err(_) => CallToolResult::error(vec![ContentBlock::text("The cache task failed.")]),
        }
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    ferriscad_core::storage::initialize().map_err(std::io::Error::other)?;
    let service = FerrisCad.serve(stdio()).await?;
    service.waiting().await?;
    Ok(())
}
