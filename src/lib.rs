// stitch_py/src/lib.rs

// use lambdas::python_bridge;
use pyo3::prelude::*;
use pyo3::types::{PyAny, PyDict, PyTuple};
// use std::collections::HashMap;
// use pyo3::wrap_pyfunction;
// use std::sync::Mutex;
// use once_cell::sync::OnceCell;
use clap::Parser;
use synthestitch;
use shlex;
use lambdas::{DSL, Symbol, SlowType, Val};
use lambdas::domains::simple::SimpleVal;
use lambdas::Domain;
use lambdas::domains::py::PyVal;

// This is a handle, it owns its own registry of primitives
#[pyclass]
pub struct StitchHandle {
    dsl: DSL<PyVal>,   // per-instance DSL (no globals)
}

#[pymethods]
impl StitchHandle {
        #[new]
        fn new() -> Self {
            Self { dsl: PyVal::new_dsl() }   // build the native DSL for Simple domain
        }

        /// Early-capture registration:
        /// Python: h.register("double", "(int)->int", py_callable)
        fn register(&mut self, symbol: &str, tp_str: &str, func: PyObject) -> PyResult<()> {
            // Parse the type string to SlowType (same parser you use in DSL constructors)
            let tp: SlowType = tp_str.parse()
                .map_err(|e| pyo3::exceptions::PyValueError::new_err(format!("type parse error: {e}")))?;

            let arity = tp.arity();

            if arity == 0 {
                let val: Val<PyVal> = Python::with_gil(|py| -> PyResult<Val<PyVal>> {
                    let value_obj = func.bind(py);

                    if value_obj.is_callable() {
                        return Err(pyo3::exceptions::PyTypeError::new_err(
                        "register(...): for arity-0 symbols, expected a value, not a callable",
                        ));
                    }

                    // Convert Python object -> Val<PyVal> using bridge in simple_python
                    let val = lambdas::domains::simple_python::py_to_val(value_obj)
                        .map_err(|e| pyo3::exceptions::PyValueError::new_err(e))?;

                    Ok(val)
                })?;

                // register the constant in the DSL (no GIL needed here)
                self.dsl.add_constant(Symbol::from(symbol), tp, val);
            } else{
                // Own the callable across GIL boundaries
                let owned: Py<PyAny> = func;

                // add to dsl
                self.dsl.add_python_primitive(Symbol::from(symbol), tp, None, owned);
            }

            Ok(())
        }

        // (Optional) Keep a getter if you want to pass &self.dsl to a runner later
        // #[allow(dead_code)]
        // pub fn _dsl_ptr(&self) -> *const DSL<SimpleVal> { &self.dsl }

        fn run_cli(&self, args: String, py: Python<'_>) -> PyResult<String> {
        let toks = shlex::split(&args)
            .ok_or_else(|| pyo3::exceptions::PyValueError::new_err("failed to parse args"))?;
        let mut argv = vec!["top_down_py".to_string()];
        argv.extend(toks);
        let cfg = synthestitch::Args::try_parse_from(&argv)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;

        let dsl = match cfg.domain {
            synthestitch::DomainChoice::Simple => None,
            synthestitch::DomainChoice::List => None,
            synthestitch::DomainChoice::Python => Some(&self.dsl)
        };

        let json = py.allow_threads(|| synthestitch::dispatch_domain(&cfg, dsl));
        Ok(json)
        }
    }

// #[pyfunction]
// fn run_top_down_cli(args: String, py: Python<'_>) -> PyResult<String> {
//     let toks = shlex::split(&args).ok_or_else(|| pyo3::exceptions::PyValueError::new_err("failed to parse args"))?;
//     let mut argv = vec!["top_down_py".to_string()];
//     argv.extend(toks);
//     let cfg = synthestitch::Args::try_parse_from(&argv)
//         .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;

//     let json = py.allow_threads(|| synthestitch::dispatch_domain(&cfg, None));
//     Ok(json)
// }

#[pymodule]
fn stitch_py(_py: Python, m: &Bound<PyModule>) -> PyResult<()> {
    m.add_class::<StitchHandle>()?;
    //m.add_function(wrap_pyfunction!(run_top_down_cli, m)?)?;
    //m.add_function(wrap_pyfunction!(run_cli, m)?)?;
    Ok(())
}
