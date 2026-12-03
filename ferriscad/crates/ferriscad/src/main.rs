use slint::ComponentHandle;

slint::include_modules!();

fn main() -> Result<(), slint::PlatformError> {
    ferriscad_core::storage::initialize().map_err(slint::PlatformError::Other)?;
    let window = MainWindow::new()?;
    window.set_version(ferriscad_core::VERSION.into());
    let weak = window.as_weak();
    window.on_query(move |part| {
        let weak = weak.clone();
        if let Some(window) = weak.upgrade() {
            window.set_busy(true);
            window.set_result("Get product data from DigiKey.".into());
        }
        std::thread::spawn(move || {
            let result = ferriscad_core::digikey::product_details(part.as_str())
                .map_or_else(|error| error.to_string(), |data| data.to_string());
            let _ = weak.upgrade_in_event_loop(move |window| {
                window.set_result(result.into());
                window.set_busy(false);
            });
        });
    });
    let weak = window.as_weak();
    window.on_search_cache(move |term| {
        let weak = weak.clone();
        if let Some(window) = weak.upgrade() {
            window.set_busy(true);
        }
        std::thread::spawn(move || {
            let result = ferriscad_core::storage::search_products_json(term.as_str())
                .unwrap_or_else(|error| error);
            let _ = weak.upgrade_in_event_loop(move |window| {
                window.set_result(result.into());
                window.set_busy(false);
            });
        });
    });
    window.run()
}
