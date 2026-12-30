//! Client of `figcraft-cli mcp`: JSON-RPC 2.0 over stdio, one message per line.

mod tabs;

use std::env;
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};

use anyhow::{Context, Result, bail};
use base64::Engine;
use base64::prelude::BASE64_STANDARD;
use serde_json::{Value, json};
use tempfile::TempDir;

use crate::raw::NodeId;
pub use tabs::Tab;

const PROTOCOL_VERSION: &str = "2025-06-18";
/// Deep enough for every tree; the server cuts at its default depth otherwise.
const FULL_DEPTH: u32 = 1000;
const MAX_BYTES: u32 = 1 << 27;

/// The JSON-RPC side, apart from the process so that it runs on any pair of streams.
struct RpcStream<R, W> {
    reader: R,
    writer: W,
    last_id: u64,
}

impl<R: BufRead, W: Write> RpcStream<R, W> {
    fn new(reader: R, writer: W) -> Self {
        Self {
            reader,
            writer,
            last_id: 0,
        }
    }

    fn send(&mut self, message: &Value) -> Result<()> {
        writeln!(self.writer, "{message}")
            .and_then(|()| self.writer.flush())
            .context("figcraft-cli mcp closed")
    }

    fn request(&mut self, method: &str, params: Value) -> Result<Value> {
        self.last_id += 1;
        let id = self.last_id;
        self.send(&json!({"jsonrpc": "2.0", "id": id, "method": method, "params": params}))?;
        loop {
            let mut line = String::new();
            if self.reader.read_line(&mut line)? == 0 {
                bail!("figcraft-cli mcp closed before it answered {method}: is the app listening?");
            }
            let mut answer: Value =
                serde_json::from_str(&line).context("figcraft-cli mcp sent no JSON")?;
            if answer["id"] != json!(id) {
                continue;
            }
            if let Some(error) = answer.get("error") {
                bail!(
                    "{method}: {}",
                    error["message"].as_str().unwrap_or("unknown error")
                );
            }
            return Ok(answer["result"].take());
        }
    }

    fn handshake(&mut self) -> Result<()> {
        let client = json!({"name": env!("CARGO_PKG_NAME"), "version": env!("CARGO_PKG_VERSION")});
        let params =
            json!({"protocolVersion": PROTOCOL_VERSION, "capabilities": {}, "clientInfo": client});
        self.request("initialize", params)?;
        self.send(&json!({"jsonrpc": "2.0", "method": "notifications/initialized"}))
    }

    /// The content parts of a tool result.
    fn call_tool(&mut self, tool: &str, arguments: Value) -> Result<Vec<Value>> {
        let mut result =
            self.request("tools/call", json!({"name": tool, "arguments": arguments}))?;
        let Value::Array(parts) = result["content"].take() else {
            bail!("{tool}: the answer has no content");
        };
        if result["isError"] == json!(true) {
            bail!("{tool}: {}", text_of(&parts));
        }
        Ok(parts)
    }
}

fn text_of(parts: &[Value]) -> String {
    parts
        .iter()
        .filter_map(|part| part["text"].as_str())
        .collect::<Vec<_>>()
        .join("\n")
}

/// Reads one document through FigCraft. The process ends with the client.
pub struct FigCraftMcpClient {
    process: Child,
    rpc: RpcStream<BufReader<ChildStdout>, ChildStdin>,
    /// Path or id of the document every call names.
    document: Value,
    tab: Option<Tab>,
    /// The only folder a headless session may write to.
    _write_root: Option<TempDir>,
}

impl FigCraftMcpClient {
    /// A session without a window on a saved file. It may read the folder of the file and write nowhere near it.
    pub fn open_file(file: &Path) -> Result<Self> {
        let path = full_path(file)?;
        let folder = Path::new(&path)
            .parent()
            .context("the file has no folder")?;
        let write_root = tempfile::tempdir()?;
        let mut command = mcp_command();
        command.arg("--headless");
        command.arg("--automation-read-root").arg(folder);
        command
            .arg("--automation-write-root")
            .arg(write_root.path().canonicalize()?);
        let mut client = Self::spawn(command, json!(path), Some(write_root))?;
        client.rpc.call_tool("open_file", json!({"path": path}))?;
        Ok(client)
    }

    /// The running app started with `figcraft --control <port>`, on the tab `wanted` names by id or name, else on
    /// the tab of `file`.
    pub fn attach(port: u16, file: &Path, wanted: Option<&str>) -> Result<Self> {
        let mut command = mcp_command();
        command.arg("--attach").arg(port.to_string());
        let mut client = Self::spawn(command, Value::Null, None)?;
        if let Some(wanted) = wanted {
            client.tab = Some(tabs::named(&mut client.rpc, wanted)?);
        } else {
            let path = full_path(file)?;
            client.tab = tabs::of_file(&mut client.rpc, &path)?;
            client.document = json!(path);
        }
        if let Some(tab) = &client.tab {
            client.document = json!(tab.id);
        }
        Ok(client)
    }

    /// The tab `attach` found by its id or name. `None` when the path of the file was enough.
    pub fn tab(&self) -> Option<&Tab> {
        self.tab.as_ref()
    }

    fn spawn(mut command: Command, document: Value, write_root: Option<TempDir>) -> Result<Self> {
        command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        let mut process = command
            .spawn()
            .with_context(|| format!("cannot start {:?}", command.get_program()))?;
        let stdout = process
            .stdout
            .take()
            .context("figcraft-cli has no stdout")?;
        let stdin = process.stdin.take().context("figcraft-cli has no stdin")?;
        let rpc = RpcStream::new(BufReader::new(stdout), stdin);
        let mut client = Self {
            process,
            rpc,
            document,
            tab: None,
            _write_root: write_root,
        };
        client.rpc.handshake()?;
        Ok(client)
    }

    /// The whole layer tree of every page. `fields` narrows what each layer carries.
    pub fn inspect_document(&mut self, fields: &[&str]) -> Result<Value> {
        let mut arguments = json!({"allPages": true, "depth": FULL_DEPTH, "maxBytes": MAX_BYTES});
        if !fields.is_empty() {
            arguments["fields"] = json!(fields);
        }
        self.call_json("inspect_document", arguments)
    }

    pub fn get_node(&mut self, id: NodeId, depth: u32) -> Result<Value> {
        self.call_json("get_node", json!({"id": id, "depth": depth}))
    }

    /// Renders layers into one PNG.
    pub fn export_png(&mut self, ids: &[NodeId], scale: f32) -> Result<Vec<u8>> {
        let arguments =
            json!({"ids": ids, "format": "png", "scale": scale, "includeBoundingBox": true});
        let parts = self.call("export", arguments)?;
        let data = parts
            .iter()
            .find_map(|part| part["data"].as_str())
            .context("export: no picture came back")?;
        BASE64_STANDARD
            .decode(data)
            .context("export: the picture is not base64")
    }

    /// The document as a `.figcraft` file, with its unsaved edits. The app keeps its path and does not take it as saved.
    pub fn archive_bytes(&mut self) -> Result<Vec<u8>> {
        let arguments = json!({"command": "file.saveAs", "params": {"data": true}});
        let answer = self.call_json("run_command", arguments)?;
        let data = answer["data"]
            .as_str()
            .context("file.saveAs: no file came back")?;
        BASE64_STANDARD
            .decode(data)
            .context("file.saveAs: the file is not base64")
    }

    fn call(&mut self, tool: &str, mut arguments: Value) -> Result<Vec<Value>> {
        arguments["document"] = self.document.clone();
        self.rpc.call_tool(tool, arguments)
    }

    fn call_json(&mut self, tool: &str, arguments: Value) -> Result<Value> {
        let answer: Value = serde_json::from_str(&text_of(&self.call(tool, arguments)?))
            .with_context(|| format!("{tool}: the answer is not JSON"))?;
        if answer
            .get("truncated")
            .is_some_and(|cut| *cut != json!(false))
        {
            bail!("{tool}: the answer came back truncated");
        }
        Ok(answer)
    }
}

impl Drop for FigCraftMcpClient {
    fn drop(&mut self) {
        // Nothing is unsaved: the client only reads. A process that is gone already is fine too.
        let _ = self.process.kill();
        let _ = self.process.wait();
    }
}

/// The installed `figcraft-cli`, else the one on `PATH`.
pub fn figcraft_cli() -> PathBuf {
    let installed = env::home_dir().map(|home| home.join(".local/bin/figcraft-cli"));
    installed
        .filter(|path| path.is_file())
        .unwrap_or_else(|| PathBuf::from("figcraft-cli"))
}

fn full_path(file: &Path) -> Result<String> {
    let path = file
        .canonicalize()
        .with_context(|| format!("cannot find {}", file.display()))?;
    Ok(path.to_str().context("the path is not UTF-8")?.to_string())
}

fn mcp_command() -> Command {
    let mut command = Command::new(figcraft_cli());
    command.arg("mcp");
    command
}

#[cfg(test)]
mod tests {
    use super::*;

    fn stream(answers: &'static str) -> RpcStream<&'static [u8], Vec<u8>> {
        RpcStream::new(answers.as_bytes(), Vec::new())
    }

    #[test]
    fn request_skips_messages_that_are_not_its_answer() {
        let mut rpc = stream(
            "{\"method\":\"notifications/progress\"}\n{\"id\":1,\"result\":{\"ok\":true}}\n",
        );
        assert_eq!(rpc.request("ping", json!({})).unwrap(), json!({"ok": true}));
        let sent: Value = serde_json::from_slice(&rpc.writer).unwrap();
        assert_eq!(
            sent,
            json!({"jsonrpc": "2.0", "id": 1, "method": "ping", "params": {}})
        );
    }

    #[test]
    fn handshake_initializes_then_notifies() {
        let mut rpc = stream("{\"id\":1,\"result\":{}}\n");
        rpc.handshake().unwrap();
        let sent = String::from_utf8(rpc.writer).unwrap();
        let methods: Vec<Value> = sent
            .lines()
            .map(|line| serde_json::from_str::<Value>(line).unwrap()["method"].take())
            .collect();
        assert_eq!(methods, ["initialize", "notifications/initialized"]);
    }

    #[test]
    fn errors_of_the_protocol_and_of_a_tool_reach_the_caller() {
        let mut rpc =
            stream("{\"id\":1,\"error\":{\"code\":-32601,\"message\":\"method not found\"}}\n");
        assert_eq!(
            rpc.request("nope", json!({})).unwrap_err().to_string(),
            "nope: method not found"
        );

        let mut rpc = stream(
            "{\"id\":1,\"result\":{\"isError\":true,\"content\":[{\"type\":\"text\",\"text\":\"no such node 9\"}]}}\n",
        );
        let error = rpc.call_tool("get_node", json!({"id": 9})).unwrap_err();
        assert_eq!(error.to_string(), "get_node: no such node 9");
    }

    #[test]
    fn a_closed_server_is_an_error() {
        assert!(stream("").request("initialize", json!({})).is_err());
    }
}
