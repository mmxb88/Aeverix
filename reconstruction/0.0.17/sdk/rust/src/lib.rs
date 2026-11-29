//! Private reconstructed SDK for a trusted native CLI. No third-party crates.
use std::{io::{self, Read, Write}, path::{Path, PathBuf}, process::{Command, Stdio}, thread, time::{Duration, Instant}};
const MAX: usize = 65536;
#[derive(Clone, Copy, Debug)]
pub enum Engine { Reference, Bytecode, IsolatedReference, IsolatedBytecode }
impl Engine { fn arg(self) -> &'static str { match self { Self::Reference => "reference", Self::Bytecode => "bytecode", Self::IsolatedReference => "isolated-reference", Self::IsolatedBytecode => "isolated-bytecode" } } }
pub struct Client { executable: PathBuf, timeout: Duration }
fn failure(s: &str) -> io::Error { io::Error::new(io::ErrorKind::Other, s) }
fn read_bounded<R: Read>(reader: R) -> io::Result<Vec<u8>> { let mut b = Vec::new(); reader.take((MAX + 1) as u64).read_to_end(&mut b)?; Ok(b) }
impl Client {
    pub fn new(executable: impl AsRef<Path>, timeout: Duration) -> io::Result<Self> {
        if timeout.is_zero() || timeout > Duration::from_secs(60) { return Err(failure("invalid timeout")); }
        Ok(Self { executable: executable.as_ref().canonicalize()?, timeout })
    }
    pub fn run(&self, code: &str, engine: Engine, budget: u32) -> io::Result<Vec<u8>> {
        self.run_with_permissions(code, engine, budget, false)
    }
    pub fn run_with_permissions(&self, code: &str, engine: Engine, budget: u32, allow_emit: bool) -> io::Result<Vec<u8>> {
        if code.len() > MAX || !(1..=10000).contains(&budget) { return Err(failure("invalid source or budget")); }
        let mut command = Command::new(&self.executable);
        command.args(["-stdin", "-engine", engine.arg(), "-budget", &budget.to_string()]);
        if allow_emit { command.arg("-allow-emit"); }
        let mut child = command.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()?;
        let mut input = child.stdin.take().unwrap(); let output = child.stdout.take().unwrap(); let errors = child.stderr.take().unwrap();
        let source = code.as_bytes().to_vec();
        let writer = thread::spawn(move || input.write_all(&source));
        let reader = thread::spawn(move || read_bounded(output));
        let err_reader = thread::spawn(move || read_bounded(errors));
        let start = Instant::now();
        let status = loop { match child.try_wait() {
            Ok(Some(s)) => break Ok(s),
            Ok(None) if start.elapsed() < self.timeout => thread::sleep(Duration::from_millis(2)),
            other => { let _ = child.kill(); let _ = child.wait(); break Err(match other { Err(e) => e, _ => io::Error::new(io::ErrorKind::TimedOut, "native execution timed out") }); }
        }};
        let written = writer.join().map_err(|_| failure("writer failed"))?;
        let out = reader.join().map_err(|_| failure("reader failed"))??;
        let err = err_reader.join().map_err(|_| failure("reader failed"))??;
        if !status?.success() || out.len() > MAX || !err.is_empty() { return Err(failure("native execution failed")); }
        written?;
        Ok(out)
    }
}
#[cfg(test)] mod tests {
    use super::*;
    #[test] fn native_integration() {
        let exe = std::env::var("AEVRIX_CLI").expect("AEVRIX_CLI must name freshly built CLI");
        let c = Client::new(exe, Duration::from_secs(5)).unwrap();
        for e in [Engine::Reference, Engine::Bytecode] {
            assert!(c.run("emit 6*7;", e, 100).is_err());
            assert_eq!(c.run_with_permissions("emit 6*7;", e, 100, true).unwrap(), b"42\n");
            assert_eq!(c.run_with_permissions(r#"emit "\xff";"#, e, 100, true).unwrap(), b"\xff\n");
            assert!(c.run_with_permissions("emit 1/0;", e, 100, true).is_err());
            assert!(c.run_with_permissions("emit 1;", e, 1, true).is_err());
        }
    }
}
