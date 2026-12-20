use pyo3::prelude::*;
use pyo3::exceptions::PyRuntimeError;

#[pyclass]
#[derive(Default)]
struct Sessions {
    last: u64,
    pending: Option<u64>,
    active: Option<u64>,
    paused: bool,
}

#[pymethods]
impl Sessions {
    #[new]
    fn new() -> Self { Self::default() }

    fn begin(&mut self) -> PyResult<u64> {
        if self.pending.is_some() { return Err(PyRuntimeError::new_err("busy")); }
        self.last = self.last.checked_add(1).ok_or_else(|| PyRuntimeError::new_err("generation overflow"))?;
        self.pending = Some(self.last);
        Ok(self.last)
    }

    fn commit(&mut self, id: u64) -> bool {
        if self.pending != Some(id) { return false; }
        self.pending = None;
        self.active = Some(id);
        self.paused = false;
        true
    }

    fn abort(&mut self, id: u64) -> bool {
        if self.pending != Some(id) { return false; }
        self.pending = None;
        true
    }

    fn pause(&mut self, paused: bool) { self.paused = paused; }
    fn current(&self, id: u64) -> bool { self.active == Some(id) }
    fn runnable(&self, id: u64) -> bool {
        self.current(id) && !self.paused && self.pending.is_none()
    }
    fn close(&mut self) {
        self.active = None;
        self.pending = None;
        self.paused = false;
    }
}

#[pymodule]
fn _cmx_sessions(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("API", 1)?;
    m.add_class::<Sessions>()
}

#[test]
fn rollback_and_invalidate() {
    let mut s = Sessions::new();
    let a = s.begin().unwrap();
    assert!(s.commit(a));
    let b = s.begin().unwrap();
    assert!(!s.runnable(a) && s.abort(b) && s.runnable(a));
    s.close();
    s.close();
    assert!(!s.commit(b) && !s.current(a));
}
