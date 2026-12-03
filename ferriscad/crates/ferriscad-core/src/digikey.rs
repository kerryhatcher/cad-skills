//! `DigiKey` Product Information V4 requests.

use std::{env, fmt, time::Duration};

use reqwest::{Url, blocking::Client, redirect::Policy};
use serde_json::Value;

/// An error from a `DigiKey` request.
#[derive(Debug)]
pub struct DigiKeyError(String);

impl fmt::Display for DigiKeyError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}
impl std::error::Error for DigiKeyError {}

/// Get product data for a manufacturer or `DigiKey` part number.
///
/// The environment must contain `DIGIKEY_CLIENT_ID` and `DIGIKEY_CLIENT_SECRET`.
/// Set `DIGIKEY_SANDBOX` to `1` to use the sandbox.
///
/// # Errors
///
/// Returns an error if the credentials, request, or response are not valid.
pub fn product_details(part_number: &str) -> Result<Value, DigiKeyError> {
    let id =
        env::var("DIGIKEY_CLIENT_ID").map_err(|_| DigiKeyError("Set DIGIKEY_CLIENT_ID.".into()))?;
    let secret = env::var("DIGIKEY_CLIENT_SECRET")
        .map_err(|_| DigiKeyError("Set DIGIKEY_CLIENT_SECRET.".into()))?;
    let host = if env::var("DIGIKEY_SANDBOX").as_deref() == Ok("1") {
        "https://sandbox-api.digikey.com"
    } else {
        "https://api.digikey.com"
    };
    let result = query(host, &id, &secret, part_number)?;
    crate::storage::store_product(part_number, host.contains("sandbox-api"), &result)
        .map_err(DigiKeyError)?;
    Ok(result)
}

fn query(host: &str, id: &str, secret: &str, part: &str) -> Result<Value, DigiKeyError> {
    if id.trim().is_empty() || secret.trim().is_empty() {
        return Err(DigiKeyError("Set the DigiKey credentials.".into()));
    }
    if part.trim().is_empty()
        || part.len() > 256
        || part.chars().any(char::is_control)
        || part == "."
        || part == ".."
    {
        return Err(DigiKeyError("Enter a valid part number.".into()));
    }
    let client = Client::builder()
        .timeout(Duration::from_secs(30))
        .redirect(Policy::none())
        .build()
        .map_err(|_| DigiKeyError("Cannot start the HTTP client.".into()))?;
    let token_response = client
        .post(format!("{host}/v1/oauth2/token"))
        .form(&[
            ("client_id", id),
            ("client_secret", secret),
            ("grant_type", "client_credentials"),
        ])
        .send()
        .map_err(|_| DigiKeyError("Cannot connect to DigiKey for a token.".into()))?;
    let status = token_response.status();
    if !status.is_success() {
        return Err(DigiKeyError(format!(
            "DigiKey token request failed ({status}). Examine the credentials."
        )));
    }
    let token: Value = token_response
        .json()
        .map_err(|_| DigiKeyError("DigiKey returned an invalid token response.".into()))?;
    let token = token
        .get("access_token")
        .and_then(Value::as_str)
        .filter(|s| !s.is_empty())
        .ok_or_else(|| DigiKeyError("DigiKey did not return an access token.".into()))?;
    let mut url =
        Url::parse(host).map_err(|_| DigiKeyError("The DigiKey URL is invalid.".into()))?;
    url.path_segments_mut()
        .map_err(|()| DigiKeyError("The DigiKey URL is invalid.".into()))?
        .extend(["products", "v4", "search", part, "productdetails"]);
    let response = client
        .get(url)
        .header("X-DIGIKEY-Client-Id", id)
        .bearer_auth(token)
        .send()
        .map_err(|_| DigiKeyError("Cannot connect to DigiKey for product data.".into()))?;
    let status = response.status();
    if !status.is_success() {
        return Err(DigiKeyError(format!(
            "DigiKey product request failed ({status}). Examine the part number and access."
        )));
    }
    response
        .json()
        .map_err(|_| DigiKeyError("DigiKey returned invalid product data.".into()))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        io::{Read, Write},
        net::TcpListener,
        thread,
    };

    #[test]
    fn query_uses_token_and_encoded_part() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = listener.local_addr().unwrap();
        let server = thread::spawn(move || {
            for n in 0..2 {
                let (mut stream, _) = listener.accept().unwrap();
                stream
                    .set_read_timeout(Some(Duration::from_secs(5)))
                    .unwrap();
                let mut bytes = [0; 8192];
                let len = stream.read(&mut bytes).unwrap();
                let request = String::from_utf8_lossy(&bytes[..len]);
                let body = if n == 0 {
                    assert!(request.starts_with("POST /v1/oauth2/token "));
                    r#"{"access_token":"test-token"}"#
                } else {
                    assert!(request.starts_with("GET /products/v4/search/A%2FB/productdetails "));
                    assert!(
                        request
                            .to_ascii_lowercase()
                            .contains("authorization: bearer test-token")
                    );
                    r#"{"Product":{"ManufacturerProductNumber":"A/B"}}"#
                };
                write!(
                    stream,
                    "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                    body.len(),
                    body
                )
                .unwrap();
            }
        });
        let result = query(
            &format!("http://{address}"),
            "test-id",
            "test-secret",
            "A/B",
        )
        .unwrap();
        assert_eq!(result["Product"]["ManufacturerProductNumber"], "A/B");
        server.join().unwrap();
    }

    #[test]
    fn rejects_empty_part() {
        assert!(query("http://127.0.0.1:1", "id", "secret", " ").is_err());
    }
}
