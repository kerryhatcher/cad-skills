use std::process::ExitCode;

fn main() -> ExitCode {
    if let Err(error) = ferriscad_core::storage::initialize() {
        eprintln!("{error}");
        return ExitCode::FAILURE;
    }
    let args: Vec<String> = std::env::args().skip(1).collect();
    match args.as_slice() {
        [] => {
            println!("Use ferriscad-cli --help for usage.");
            ExitCode::SUCCESS
        }
        [arg] if arg == "--help" || arg == "-h" => {
            println!(
                "Usage: ferriscad-cli digikey <part-number>\n       ferriscad-cli search-cache <term>\n       ferriscad-cli --version"
            );
            ExitCode::SUCCESS
        }
        [arg] if arg == "--version" || arg == "-V" => {
            println!("ferriscad-cli {}", ferriscad_core::VERSION);
            ExitCode::SUCCESS
        }
        [command, part] if command == "digikey" => {
            match ferriscad_core::digikey::product_details(part) {
                Ok(data) => {
                    println!("{data}");
                    ExitCode::SUCCESS
                }
                Err(error) => {
                    eprintln!("{error}");
                    ExitCode::FAILURE
                }
            }
        }
        [command, term] if command == "search-cache" => {
            match ferriscad_core::storage::search_products_json(term) {
                Ok(data) => {
                    println!("{data}");
                    ExitCode::SUCCESS
                }
                Err(error) => {
                    eprintln!("{error}");
                    ExitCode::FAILURE
                }
            }
        }
        _ => {
            eprintln!("Invalid arguments. Use --help for usage.");
            ExitCode::FAILURE
        }
    }
}
