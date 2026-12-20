//! Job de Windows: al cerrar su manejador muere todo el árbol de procesos.

use std::io::{Error, Result};

use tokio::process::Child;
use windows_sys::Win32::Foundation::{CloseHandle, HANDLE};
use windows_sys::Win32::System::JobObjects::{
    AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation,
    SetInformationJobObject, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
};

pub struct Job(HANDLE);

// SAFETY: un manejador de job se puede usar y cerrar desde cualquier hilo.
unsafe impl Send for Job {}

impl Job {
    pub fn adopt(child: &Child) -> Result<Self> {
        // SAFETY: sin atributos ni nombre; el resultado se comprueba.
        let handle = unsafe { CreateJobObjectW(std::ptr::null(), std::ptr::null()) };
        if handle.is_null() {
            return Err(Error::last_os_error());
        }
        let job = Self(handle);
        let mut limits = JOBOBJECT_EXTENDED_LIMIT_INFORMATION::default();
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        // SAFETY: el puntero y el tamaño describen `limits`, vivo durante la llamada.
        let configured = unsafe {
            SetInformationJobObject(
                job.0,
                JobObjectExtendedLimitInformation,
                std::ptr::from_ref(&limits).cast(),
                size_of_val(&limits) as u32,
            )
        };
        if configured == 0 {
            return Err(Error::last_os_error());
        }
        // Si el proceso ya terminó no hay nada que vigilar.
        if let Some(process) = child.raw_handle() {
            // SAFETY: ambos manejadores están abiertos.
            if unsafe { AssignProcessToJobObject(job.0, process) } == 0 {
                return Err(Error::last_os_error());
            }
        }
        Ok(job)
    }
}

impl Drop for Job {
    fn drop(&mut self) {
        // SAFETY: el manejador es propio y se cierra una sola vez.
        unsafe { CloseHandle(self.0) };
    }
}

#[cfg(test)]
mod tests {
    use std::process::Stdio;
    use std::time::Duration;

    use super::*;

    #[tokio::test]
    async fn closing_the_job_kills_the_grandchildren() {
        // El nieto (ping) hereda la tubería: solo se cierra cuando él muere.
        let child = tokio::process::Command::new("cmd")
            .args(["/c", "ping -n 30 127.0.0.1"])
            .stdout(Stdio::piped())
            .spawn()
            .expect("cmd");
        let job = Job::adopt(&child).expect("job");
        tokio::time::sleep(Duration::from_millis(500)).await;
        drop(job);
        tokio::time::timeout(Duration::from_secs(5), child.wait_with_output())
            .await
            .expect("el árbol sigue vivo")
            .expect("salida");
    }
}
