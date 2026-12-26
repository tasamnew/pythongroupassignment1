import { useState } from 'react'
import './App.css'

const API = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:5000/api').replace(/\/+$/, '')

const groupMembers = [
  { name: 'Samrawit Birhanu', id: 'TTBR/0204/18' },
  { name: 'Temesgen Asamnew', id: 'TTBR/0236/18' },
  { name: 'Abdi Abebe', id: 'TTBR/0002/18' },
  { name: 'Huzeyfa Mifta', id: 'TTBR/0131/18' },
]

const emptyStudent = {
  student_id: '',
  full_name: '',
  email: '',
  program: '',
  password: '',
  cgpa: '0.00',
}

function App() {
  const [role, setRole] = useState('student')
  const [token, setToken] = useState('')
  const [loggedIn, setLoggedIn] = useState(false)

  const [key, setKey] = useState('')
  const [registrationKey, setRegistrationKey] = useState('')

  const [studentId, setStudentId] = useState('')
  const [password, setPassword] = useState('')

  const [lookupId, setLookupId] = useState('')
  const [foundStudent, setFoundStudent] = useState(null)
  const [foundCgpa, setFoundCgpa] = useState('')

  const [form, setForm] = useState(emptyStudent)
  const [editingId, setEditingId] = useState(null)
  const [cgpa, setCgpa] = useState('')

  const [students, setStudents] = useState([])
  const [myStudent, setMyStudent] = useState(null)
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  // Common API request function
  async function request(path, method = 'GET', data, authenticated = true) {
    try {
      const headers = {
        'Content-Type': 'application/json',
      }

      if (authenticated && token) {
        headers.Authorization = `Bearer ${token}`
      }

      const response = await fetch(`${API}${path}`, {
        method,
        headers,
        body: data === undefined ? undefined : JSON.stringify(data),
      })

      const text = await response.text()
      let result = {}
      try {
        result = text ? JSON.parse(text) : {}
      } catch {
        throw new Error(`Server returned invalid JSON (HTTP ${response.status}).`)
      }

      if (!response.ok) {
        throw new Error(result.message || result.error || `Request failed (HTTP ${response.status}).`)
      }

      return result
    } catch (error) {
      setMessage(error.message || 'Failed to reach server.')
      return null
    }
  }

  // Select user role
  function changeRole(nextRole) {
    setRole(nextRole)
    setToken('')
    setLoggedIn(false)
    setKey('')
    setRegistrationKey('')
    setStudentId('')
    setPassword('')
    setLookupId('')
    setFoundStudent(null)
    setFoundCgpa('')
    setForm(emptyStudent)
    setStudents([])
    setMyStudent(null)
    setEditingId(null)
    setCgpa('')
    setMessage('')
  }

  // Login
  async function login(event) {
    event.preventDefault()
    setBusy(true)
    setMessage('')

    const data = role === 'student'
      ? {
          role: 'student',
          student_id: studentId.trim(),
          password,
        }
      : {
          role,
          key,
        }

    const result = await request('/auth/login', 'POST', data, false)

    if (result) {
      setToken(result.token)
      setLoggedIn(true)
      setMessage(`Welcome! You are logged in as ${role}.`)
    }

    setBusy(false)
  }

  // Student self-registration
  async function registerStudent(event) {
    event.preventDefault()
    setBusy(true)
    setMessage('')

    const data = {
      ...form,
      name: form.full_name.trim(),
      registration_key: registrationKey,
      cgpa: Number(form.cgpa),
    }

    const result = await request('/students/register', 'POST', data, false)

    if (result) {
      setForm(emptyStudent)
      setRegistrationKey('')
      setMessage('Registration successful. You can now log in.')
    }

    setBusy(false)
  }

  // Registrar creates a student
  async function createStudent(event) {
    event.preventDefault()
    setBusy(true)
    setMessage('')

    const data = {
      ...form,
      name: form.full_name.trim(),
      cgpa: Number(form.cgpa),
    }

    const result = await request('/registrar/students', 'POST', data)

    if (result) {
      setForm(emptyStudent)
      setMessage('Student registered successfully.')
      await loadStudents()
    }

    setBusy(false)
  }

  // Load all students
  async function loadStudents() {
    const result = await request('/registrar/students')

    if (result) {
      setStudents(result.students || result.data || [])
    }
  }

  // Find student by ID (Registrar & Teacher)
  async function findStudentById(event) {
    if (event) event.preventDefault()
    const targetId = lookupId.trim()
    if (!targetId) {
      setMessage('Please enter a Student ID.')
      return
    }

    setBusy(true)
    setMessage('')

    const result = await request(`/registrar/students/${encodeURIComponent(targetId)}`)

    if (result) {
      const student = result.student || result.data || null
      setFoundStudent(student)
      setFoundCgpa(student ? String(Number(student.cgpa).toFixed(2)) : '')
      setMessage(student ? `Found student ${student.student_id}.` : 'Student not found.')
    } else {
      setFoundStudent(null)
      setFoundCgpa('')
    }

    setBusy(false)
  }

  // Teacher updates CGPA directly from Find by ID card
  async function updateFoundCgpa(event) {
    event.preventDefault()
    if (!foundStudent) return

    const value = Number(foundCgpa)
    if (foundCgpa === '' || !Number.isFinite(value) || value < 0 || value > 4) {
      setMessage('CGPA must be between 0.00 and 4.00.')
      return
    }

    setBusy(true)
    setMessage('')

    const result = await request(
      `/teacher/students/${encodeURIComponent(foundStudent.student_id)}/cgpa`,
      'PATCH',
      { cgpa: value }
    )

    if (result) {
      const updated = result.student || result.data || { ...foundStudent, cgpa: value }
      setFoundStudent(updated)
      setFoundCgpa(String(Number(updated.cgpa).toFixed(2)))
      setMessage(`CGPA updated successfully for ${updated.student_id}.`)
      await loadStudents()
    }

    setBusy(false)
  }

  function renderFindByIdBar() {
    return (
      <div className="find-by-id-bar">
        <form onSubmit={findStudentById} className="find-by-id-form">
          <input
            placeholder="Enter Student ID"
            value={lookupId}
            onChange={e => setLookupId(e.target.value)}
            required
          />
          <button type="submit" disabled={busy}>
            Find by ID
          </button>
          {foundStudent && (
            <button
              type="button"
              onClick={() => {
                setFoundStudent(null)
                setLookupId('')
                setFoundCgpa('')
              }}
            >
              Clear
            </button>
          )}
        </form>

        {foundStudent && (
          <div className="student-card">
            <p><strong>ID:</strong> {foundStudent.student_id}</p>
            <p><strong>Name:</strong> {foundStudent.full_name || foundStudent.name}</p>
            <p><strong>Email:</strong> {foundStudent.email}</p>
            <p><strong>Program:</strong> {foundStudent.program}</p>
            <p><strong>CGPA:</strong> {Number(foundStudent.cgpa).toFixed(2)}</p>

            {role === 'registrar' && (
              <>
                <button
                  type="button"
                  onClick={() => startEdit(foundStudent)}
                >
                  Edit
                </button>
                <button
                  type="button"
                  onClick={() => deleteStudent(foundStudent.student_id)}
                >
                  Delete
                </button>
              </>
            )}

            {role === 'teacher' && (
              <form onSubmit={updateFoundCgpa} style={{ marginTop: '10px' }}>
                <label>
                  Update CGPA (0.00 - 4.00)
                  <input
                    type="number"
                    min="0"
                    max="4"
                    step="0.01"
                    value={foundCgpa}
                    onChange={e => setFoundCgpa(e.target.value)}
                    required
                  />
                </label>
                <button type="submit" disabled={busy}>
                  Save CGPA
                </button>
              </form>
            )}
          </div>
        )}
      </div>
    )
  }

  // Edit student information
  function startEdit(student) {
    setEditingId(student.student_id)

    setForm({
      student_id: student.student_id,
      full_name: student.full_name || student.name || '',
      email: student.email,
      program: student.program,
      password: '',
      cgpa: String(student.cgpa),
    })
  }

  async function updateStudent(event) {
    event.preventDefault()
    setBusy(true)
    setMessage('')

    const data = {
      full_name: form.full_name,
      name: form.full_name.trim(),
      email: form.email,
      program: form.program,
    }

    const result = await request(
      `/registrar/students/${encodeURIComponent(editingId)}`,
      'PUT',
      data
    )

    if (result) {
      const updated = result.student || result.data || null
      if (updated && foundStudent?.student_id === editingId) {
        setFoundStudent(updated)
        setFoundCgpa(String(Number(updated.cgpa).toFixed(2)))
      }
      setEditingId(null)
      setForm(emptyStudent)
      setMessage('Student information updated.')
      await loadStudents()
    }

    setBusy(false)
  }

  // Delete student
  async function deleteStudent(id) {
    if (!window.confirm('Are you sure you want to delete this student?')) {
      return
    }

    const result = await request(
      `/registrar/students/${encodeURIComponent(id)}`,
      'DELETE'
    )

    if (result) {
      setMessage('Student deleted successfully.')
      if (foundStudent?.student_id === id) {
        setFoundStudent(null)
        setFoundCgpa('')
      }
      await loadStudents()
    }
  }

  // Teacher changes CGPA
  async function updateCgpa(event) {
    event.preventDefault()

    const value = Number(cgpa)

    if (cgpa === '' || !Number.isFinite(value) || value < 0 || value > 4) {
      setMessage('CGPA must be between 0.00 and 4.00.')
      return
    }

    setBusy(true)
    setMessage('')

    const targetId = studentId.trim()
    const result = await request(
      `/teacher/students/${encodeURIComponent(targetId)}/cgpa`,
      'PATCH',
      { cgpa: value }
    )

    if (result) {
      const updated = result.student || result.data || null
      if (updated && foundStudent?.student_id === targetId) {
        setFoundStudent(updated)
        setFoundCgpa(String(Number(updated.cgpa).toFixed(2)))
      }
      setMessage(`CGPA updated successfully for ${targetId}.`)
      setCgpa('')
      await loadStudents()
    }

    setBusy(false)
  }

  // Student views personal information
  async function loadMyInformation() {
    const result = await request('/student/me')

    if (result) {
      setMyStudent(result.student || result.data || null)
    }
  }

  // Teacher exports and downloads students_export.txt directly
  async function exportStudents() {
    setBusy(true)
    setMessage('')

    try {
      const headers = {}
      if (token) {
        headers.Authorization = `Bearer ${token}`
      }

      const response = await fetch(`${API}/teacher/export/download`, {
        method: 'GET',
        headers,
      })

      if (!response.ok) {
        const text = await response.text()
        let result = {}
        try {
          result = text ? JSON.parse(text) : {}
        } catch {
          result = {}
        }
        throw new Error(result.message || result.error || `Export failed (HTTP ${response.status}).`)
      }

      const disposition = response.headers.get('Content-Disposition') || ''
      const match = disposition.match(/filename="?([^"]+)"?/i)
      const filename = match ? match[1] : 'students_export.txt'

      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)

      setMessage(`Export successful! Downloaded ${filename}.`)
    } catch (error) {
      setMessage(error.message || 'Failed to download export file.')
    } finally {
      setBusy(false)
    }
  }

  // Logout
  async function logout() {
    await request('/auth/logout', 'POST')

    setToken('')
    setLoggedIn(false)
    setStudents([])
    setMyStudent(null)
    setFoundStudent(null)
    setFoundCgpa('')
    setLookupId('')
    setMessage('You have logged out.')
    setKey('')
    setPassword('')
    setStudentId('')
    setForm(emptyStudent)
    setEditingId(null)
  }

  // Student form fields
  function studentFields(includeCgpa = true) {
    return (
      <>
        <label>
          Student ID
          <input
            value={form.student_id}
            onChange={e =>
              setForm({ ...form, student_id: e.target.value })
            }
            disabled={editingId !== null}
            required
          />
        </label>

        <label>
          Full name
          <input
            value={form.full_name}
            onChange={e =>
              setForm({ ...form, full_name: e.target.value })
            }
            required
          />
        </label>

        <label>
          Email
          <input
            type="email"
            value={form.email}
            onChange={e =>
              setForm({ ...form, email: e.target.value })
            }
            required
          />
        </label>

        <label>
          Program
          <input
            value={form.program}
            onChange={e =>
              setForm({ ...form, program: e.target.value })
            }
            required
          />
        </label>

        {editingId === null && (
          <label>
            Student password
            <input
              type="password"
              minLength="8"
              value={form.password}
              onChange={e =>
                setForm({ ...form, password: e.target.value })
              }
              required
            />
          </label>
        )}

        {includeCgpa && (
          <label>
            Initial CGPA
            <input
              type="number"
              min="0"
              max="4"
              step="0.01"
              value={form.cgpa}
              onChange={e =>
                setForm({ ...form, cgpa: e.target.value })
              }
              required
            />
          </label>
        )}
      </>
    )
  }

  return (
    <main className="app">
      <h1>
        <img
          src="/logo.png"
          alt="Group logo"
          style={{
            width: '50px',
            height: '50px',
            objectFit: 'contain',
            verticalAlign: 'middle',
            marginRight: '12px',
          }}
        />
        Student Registration System
      </h1>

      {!loggedIn && (
        <div className="auth-layout">
          <section className="auth-main">
            <h2>Select Your Role</h2>

            <div className="role-buttons">
              <button onClick={() => changeRole('student')}>Student</button>
              <button onClick={() => changeRole('registrar')}>Registrar</button>
              <button onClick={() => changeRole('teacher')}>Teacher</button>
            </div>

            <h2>{role.charAt(0).toUpperCase() + role.slice(1)} Login</h2>

            <form onSubmit={login}>
              {role === 'student' ? (
                <>
                  <label>
                    Student ID
                    <input
                      value={studentId}
                      onChange={e => setStudentId(e.target.value)}
                      required
                    />
                  </label>

                  <label>
                    Password
                    <input
                      type="password"
                      value={password}
                      onChange={e => setPassword(e.target.value)}
                      required
                    />
                  </label>
                </>
              ) : (
                <label>
                  {role.charAt(0).toUpperCase() + role.slice(1)} Key
                  <input
                    type="password"
                    value={key}
                    onChange={e => setKey(e.target.value)}
                    required
                  />
                </label>
              )}

              <button disabled={busy}>
                {busy ? 'Please wait...' : 'Login'}
              </button>
            </form>

            {role === 'student' && (
              <>
                <hr />
                <h2>New Student Registration</h2>

                <form onSubmit={registerStudent}>
                  {studentFields()}

                  <label>
                    Student Registration Key
                    <input
                      type="password"
                      value={registrationKey}
                      onChange={e => setRegistrationKey(e.target.value)}
                      required
                    />
                  </label>

                  <button disabled={busy}>Register as Student</button>
                </form>
              </>
            )}
          </section>

          <aside className="group-members">
            <h2>Our Group Members</h2>
            <p className="group-subtitle">Student Registration System Project</p>

            {groupMembers.map((member, index) => (
              <div className="member-card" key={member.id}>
                <div className="member-number">{index + 1}</div>
                <div>
                  <h3>{member.name}</h3>
                  <p>{member.id}</p>
                </div>
              </div>
            ))}
          </aside>
        </div>
      )}

      {loggedIn && (
        <>
          <div className="dashboard-header">
            <h2>{role.charAt(0).toUpperCase() + role.slice(1)} Dashboard</h2>
            <button onClick={logout}>Logout</button>
          </div>

          {role === 'student' && (
            <section>
              <h3>My Academic Information</h3>

              <button onClick={loadMyInformation}>View My Information</button>

              {myStudent && (
                <div className="student-card">
                  <p><strong>Student ID:</strong> {myStudent.student_id}</p>
                  <p><strong>Name:</strong> {myStudent.full_name || myStudent.name}</p>
                  <p><strong>Email:</strong> {myStudent.email}</p>
                  <p><strong>Program:</strong> {myStudent.program}</p>
                  <p><strong>CGPA:</strong> {Number(myStudent.cgpa).toFixed(2)}</p>
                </div>
              )}
            </section>
          )}

          {role === 'registrar' && (
            <section>
              {renderFindByIdBar()}

              <hr />

              <h3>{editingId ? 'Edit Student' : 'Register New Student'}</h3>

              <form onSubmit={editingId ? updateStudent : createStudent}>
                {studentFields(false)}

                <button disabled={busy}>
                  {editingId ? 'Save Changes' : 'Register Student'}
                </button>

                {editingId && (
                  <button
                    type="button"
                    onClick={() => {
                      setEditingId(null)
                      setForm(emptyStudent)
                    }}
                  >
                    Cancel Editing
                  </button>
                )}
              </form>

              <hr />

              <h3>Manage Student Records</h3>

              <button onClick={loadStudents}>Load All Students</button>

              {students.map(student => (
                <div className="student-card" key={student.student_id}>
                  <p><strong>ID:</strong> {student.student_id}</p>
                  <p><strong>Name:</strong> {student.full_name || student.name}</p>
                  <p><strong>Email:</strong> {student.email}</p>
                  <p><strong>Program:</strong> {student.program}</p>

                  <button onClick={() => startEdit(student)}>Edit</button>
                  <button onClick={() => deleteStudent(student.student_id)}>Delete</button>
                </div>
              ))}
            </section>
          )}

          {role === 'teacher' && (
            <section>
              {renderFindByIdBar()}

              <hr />

              <h3>Student Records</h3>

              <button onClick={loadStudents}>Load All Students</button>

              {students.map(student => (
                <div className="student-card" key={student.student_id}>
                  <p><strong>ID:</strong> {student.student_id}</p>
                  <p><strong>Name:</strong> {student.full_name || student.name}</p>
                  <p><strong>Program:</strong> {student.program}</p>
                  <p><strong>CGPA:</strong> {Number(student.cgpa).toFixed(2)}</p>
                </div>
              ))}

              <hr />

              <h3>Update Student CGPA</h3>

              <form onSubmit={updateCgpa}>
                <label>
                  Student ID
                  <input
                    value={studentId}
                    onChange={e => setStudentId(e.target.value)}
                    required
                  />
                </label>

                <label>
                  New CGPA (0.00 - 4.00)
                  <input
                    type="number"
                    min="0"
                    max="4"
                    step="0.01"
                    value={cgpa}
                    onChange={e => setCgpa(e.target.value)}
                    required
                  />
                </label>

                <button disabled={busy}>Update CGPA</button>
              </form>

              <hr />

              <h3>Export Student Records</h3>

              <button onClick={exportStudents} disabled={busy}>
                {busy ? 'Exporting...' : 'Export to TXT File'}
              </button>
            </section>
          )}
        </>
      )}

      {message && (
        <p className="message" role="status">
          {message}
        </p>
      )}
    </main>
  )
}

export default App