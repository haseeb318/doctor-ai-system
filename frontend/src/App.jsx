import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { DemoDataProvider } from './context/DemoDataContext'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Patients from './pages/Patients'
import Consultations from './pages/Consultations'
import ClinicalNotes from './pages/ClinicalNotes'
import Prescriptions from './pages/Prescriptions'
import Settings from './pages/Settings'

function App() {
  return (
    <DemoDataProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<Dashboard />} />
          <Route path="/patients" element={<Patients />} />
          <Route path="/consultations" element={<Consultations />} />
          <Route path="/clinical-notes" element={<ClinicalNotes />} />
          <Route path="/prescriptions" element={<Prescriptions />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </DemoDataProvider>
  )
}

export default App
