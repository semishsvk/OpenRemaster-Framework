// This command only speaks a fixed protocol to the foreground session owner.
// The webview never supplies paths, executable names or arguments.
use std::io::{BufRead, Read, Write};
use std::sync::Mutex;

static READY: Mutex<bool> = Mutex::new(false);

fn enabled() -> bool {
    cfg!(feature = "custom-protocol")
        && std::env::args_os().nth(1).as_deref() == Some(std::ffi::OsStr::new("--project-session"))
}

fn checking() -> bool {
    enabled()
        && cfg!(debug_assertions)
        && std::env::args_os().nth(2).as_deref() == Some(std::ffi::OsStr::new("--check"))
}

pub fn setup(builder: tauri::Builder<tauri::Wry>) -> tauri::Builder<tauri::Wry> {
    if !checking() {
        return builder;
    }
    builder.on_page_load(|view, payload| {
        if view.label() != "main"
            || payload.url().host_str() != Some("tauri.localhost")
            || !matches!(payload.event(), tauri::webview::PageLoadEvent::Finished)
        {
            return;
        }
        #[cfg(debug_assertions)]
        if checking() {
            let _ = view.eval(include_str!("project_check.js"));
        }
    })
}

fn exchange(task: &str) -> Result<String, String> {
    let mut ready = READY.try_lock().map_err(|_| "Session busy")?;
    match task {
        "glca" => *ready = false,
        "godot" if *ready => (),
        _ => return Err("Invalid project operation".into()),
    }
    {
        let mut out = std::io::stdout().lock();
        writeln!(out, "STUDIO_REQUEST {task}")
            .and_then(|_| out.flush())
            .map_err(|_| "Session closed")?;
    }
    let mut reply = String::new();
    std::io::stdin()
        .lock()
        .take(1_048_577)
        .read_line(&mut reply)
        .map_err(|_| "Session read failed")?;
    if !reply.ends_with('\n') || reply.len() > 1_048_576 {
        return Err("Invalid session reply".into());
    }
    let value: String = serde_json::from_str(&reply).map_err(|_| "Operation failed")?;
    *ready = true;
    Ok(value)
}

#[tauri::command]
pub async fn project_session(window: tauri::WebviewWindow, task: String) -> Result<String, String> {
    let url = window.url().map_err(|_| "No local URL")?;
    if checking() {
        eprintln!("project op={task} page={:?}", url.fragment());
    }
    if !enabled()
        || window.label() != "main"
        || url.host_str() != Some("tauri.localhost")
        || !matches!(url.scheme(), "http" | "https")
        || url.port().is_some()
    {
        return Err("Project session unavailable".into());
    }
    if checking() && matches!(task.as_str(), "check-ok" | "check-failed") {
        println!("STUDIO_TEST {task}");
        window.close().map_err(|_| "Window close failed")?;
        return Ok(String::new());
    }
    if task == "available" {
        return Ok("ready".into());
    }
    if url.fragment() != Some("projects") {
        return Err("Open Projects first".into());
    }
    tauri::async_runtime::spawn_blocking(move || exchange(&task))
        .await
        .map_err(|_| "Session interrupted".to_string())?
}
