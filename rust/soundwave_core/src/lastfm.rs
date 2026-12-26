use std::collections::HashMap;
use std::time::Duration;

use md5::{Digest, Md5};

pub fn sign_params(params: &HashMap<String, String>, api_secret: &str) -> String {
    let mut pairs: Vec<(&String, &String)> = params
        .iter()
        .filter(|(k, _)| k.as_str() != "format")
        .collect();
    pairs.sort_by(|a, b| a.0.cmp(b.0));

    let mut sig_str = String::new();
    for (k, v) in pairs {
        sig_str.push_str(k);
        sig_str.push_str(v);
    }
    sig_str.push_str(api_secret);

    let mut hasher = Md5::new();
    hasher.update(sig_str.as_bytes());
    format!("{:x}", hasher.finalize())
}

pub fn post_signed_request(
    base_url: &str,
    params: &HashMap<String, String>,
) -> Result<String, String> {
    let form_body: String = params
        .iter()
        .map(|(k, v)| format!("{}={}", urlencoding::encode(k), urlencoding::encode(v)))
        .collect::<Vec<_>>()
        .join("&");

    let agent = ureq::AgentBuilder::new()
        .timeout(Duration::from_secs(10))
        .build();

    let resp = agent
        .post(base_url)
        .set("Content-Type", "application/x-www-form-urlencoded")
        .send_string(&form_body)
        .map_err(|e| match e {
            ureq::Error::Status(code, r) => format!("HTTP error {}: {}", code, r.status_text()),
            ureq::Error::Transport(t) => format!("Network error: {}", t),
        })?;

    let body = resp
        .into_string()
        .map_err(|e| format!("Invalid response format: {}", e))?;

    let parsed: serde_json::Value =
        serde_json::from_str(&body).map_err(|e| format!("Invalid response format: {}", e))?;

    if let Some(err_val) = parsed.get("error") {
        let is_err = err_val.as_i64().map(|n| n != 0).unwrap_or(false)
            || err_val.as_str().map(|s| !s.is_empty()).unwrap_or(false);
        if is_err {
            let msg = parsed
                .get("message")
                .and_then(|m| m.as_str())
                .unwrap_or("Unknown error");
            return Err(format!("{} (code: {})", msg, err_val));
        }
    }

    Ok(body)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_lastfm_md5_signature() {
        let mut p = HashMap::new();
        p.insert("method".to_string(), "auth.getSession".to_string());
        p.insert("api_key".to_string(), "abc".to_string());
        p.insert("token".to_string(), "xyz".to_string());
        p.insert("format".to_string(), "json".to_string());
        let sig = sign_params(&p, "secret123");
        assert_eq!(sig.len(), 32);
    }
}
