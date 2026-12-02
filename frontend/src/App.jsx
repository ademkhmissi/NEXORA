import { useState, useEffect } from "react";
import "./App.css";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8010";

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

const REQUEST_STATUS_LABELS = {
  pending: "Pending",
  accepted: "Accepted",
  rejected: "Rejected",
};

function getPasswordStrength(password) {
  if (!password) return "";

  let score = 0;
  if (password.length >= 8) score += 1;
  if (password.length >= 12) score += 1;
  if (/[a-z]/.test(password) && /[A-Z]/.test(password)) score += 1;
  if (/\d/.test(password)) score += 1;
  if (/[^A-Za-z0-9]/.test(password)) score += 1;

  if (password.length < 8 || score <= 2) return "Weak";
  return score === 3 ? "Medium" : "Strong";
}

const toDateTimeLocal = (value) => {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const localDate = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return localDate.toISOString().slice(0, 16);
};

const apiFetch = (endpoint, options = {}) => {
  const token = localStorage.getItem("nexora_token");

  return fetch(`${API_URL}${endpoint}`, {
    ...options,
    headers: {
      ...(options.headers || {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
};

function PublicSchoolRegistration() {
  const [form, setForm] = useState({
    establishment_name: "",
    responsible_full_name: "",
    email: "",
    phone: "",
    address: "",
    notes: "",
  });

  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [success, setSuccess] = useState(false);

  const handleChange = (e) => {
    setForm({
      ...form,
      [e.target.name]: e.target.value,
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setMessage("");
    setSuccess(false);

    try {
      const response = await fetch(`${API_URL}/register-school`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(form),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Unable to submit your registration request."
        );
      }

      setSuccess(true);
      setMessage(
        "Your registration request has been sent successfully. It is awaiting validation by the administrator. You will receive an email as soon as a decision is made."
      );

      setForm({
        establishment_name: "",
        responsible_full_name: "",
        email: "",
        phone: "",
        address: "",
        notes: "",
      });
    } catch (error) {
      setMessage(error.message || "An error occurred.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        background: "#faf7f2",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        padding: "30px 16px",
      }}
    >
      <div
        style={{
          width: "100%",
          maxWidth: "650px",
          background: "#ffffff",
          padding: "35px",
          borderRadius: "18px",
          boxShadow: "0 8px 30px rgba(0,0,0,0.07)",
        }}
      >
        <h1 style={{ color: "#c96825", marginBottom: "8px" }}>NEXORA</h1>

        <h2>Register Your School</h2>

        <p style={{ color: "#777", marginBottom: "25px" }}>
          Submit your school information to request access to NEXORA.
        </p>

        {message && (
          <div
            style={{
              padding: "12px",
              borderRadius: "8px",
              marginBottom: "20px",
              background: success ? "#e8f5e9" : "#fdecea",
              color: success ? "#256029" : "#b42318",
            }}
          >
            {message}
          </div>
        )}

        {!success && (
          <form onSubmit={handleSubmit}>
            <div className="form-field">
              <label>School Name *</label>
              <input
                name="establishment_name"
                value={form.establishment_name}
                onChange={handleChange}
                minLength="2"
                maxLength="150"
                required
              />
            </div>

            <div className="form-field">
              <label>Responsible Person Full Name *</label>
              <input
                name="responsible_full_name"
                value={form.responsible_full_name}
                onChange={handleChange}
                minLength="2"
                maxLength="150"
                required
              />
            </div>

            <div className="form-field">
              <label>Professional Email *</label>
              <input
                type="email"
                name="email"
                value={form.email}
                onChange={handleChange}
                maxLength="150"
                required
              />
            </div>

            <div className="form-field">
              <label>Phone Number *</label>
              <input
                type="tel"
                name="phone"
                value={form.phone}
                onChange={handleChange}
                minLength="6"
                maxLength="30"
                required
              />
            </div>

            <div className="form-field">
              <label>School Address</label>
              <input
                name="address"
                value={form.address}
                onChange={handleChange}
                maxLength="255"
              />
            </div>

            <div className="form-field">
              <label>Additional Notes</label>
              <textarea
                name="notes"
                value={form.notes}
                onChange={handleChange}
                rows="3"
              />
            </div>

            <button
              type="submit"
              className="primary-btn"
              disabled={loading}
              style={{ width: "100%", marginTop: "15px" }}
            >
              {loading ? "Submitting..." : "Submit Registration"}
            </button>
          </form>
        )}

        <p style={{ textAlign: "center", marginTop: "22px" }}>
          Already have an account?{" "}
          <a href="/" style={{ color: "#c96825" }}>
            Back to Login
          </a>
        </p>
      </div>
    </div>
  );
}

function SetNewPasswordPage() {
  const token = new URLSearchParams(window.location.search).get("token");

  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [success, setSuccess] = useState(false);

  const strength = getPasswordStrength(password);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setMessage("");

    if (!token) {
      setMessage("Invalid or missing activation link.");
      return;
    }

    if (password.length < 8) {
      setMessage("Password must contain at least 8 characters.");
      return;
    }

    if (password !== confirmPassword) {
      setMessage("Passwords do not match.");
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/set-new-password`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          token,
          new_password: password,
          confirm_password: confirmPassword,
        }),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Unable to activate your account."
        );
      }

      setSuccess(true);
      setMessage(
        "Your password has been created successfully. You can now log in to NEXORA. Redirecting to the login page..."
      );
      setTimeout(() => {
        window.location.href = "/";
      }, 4000);
    } catch (error) {
      setMessage(error.message || "An error occurred.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        background: "#faf7f2",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        padding: "25px",
      }}
    >
      <div
        style={{
          width: "100%",
          maxWidth: "480px",
          background: "#fff",
          padding: "35px",
          borderRadius: "18px",
          boxShadow: "0 8px 30px rgba(0,0,0,0.07)",
        }}
      >
        <h1 style={{ color: "#c96825" }}>NEXORA</h1>
        <h2>Create Your Password</h2>
        <p style={{ color: "#777" }}>
          Set a secure password to activate your school administrator account.
        </p>

        {message && (
          <div
            style={{
              padding: "12px",
              borderRadius: "8px",
              margin: "18px 0",
              background: success ? "#e8f5e9" : "#fdecea",
              color: success ? "#256029" : "#b42318",
            }}
          >
            {message}
          </div>
        )}

        {!success && (
          <form onSubmit={handleSubmit}>
            <div className="form-field">
              <label>New Password *</label>
              <input
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength="8"
                maxLength="72"
                required
              />
              {strength && (
                <small
                  style={{
                    color:
                      strength === "Strong"
                        ? "#287d46"
                        : strength === "Medium"
                        ? "#c96825"
                        : "#b42318",
                  }}
                >
                  Password strength: {strength}
                </small>
              )}
            </div>

            <div className="form-field">
              <label>Confirm Password *</label>
              <input
                type={showPassword ? "text" : "password"}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                maxLength="72"
                required
              />
            </div>

            <label style={{ display: "flex", gap: "8px", margin: "12px 0" }}>
              <input
                type="checkbox"
                checked={showPassword}
                onChange={(e) => setShowPassword(e.target.checked)}
              />
              Show password
            </label>

            <button
              type="submit"
              className="primary-btn"
              disabled={loading || !token}
              style={{ width: "100%", marginTop: "12px" }}
            >
              {loading ? "Activating..." : "Activate Account"}
            </button>
          </form>
        )}

        {success && (
          <button
            className="primary-btn"
            onClick={() => (window.location.href = "/")}
            style={{ width: "100%", marginTop: "15px" }}
          >
            Go to Login
          </button>
        )}
      </div>
    </div>
  );
}

function App() {
  const [publicView, setPublicView] = useState(() => {
    const path = window.location.pathname;

    if (path === "/register-school") {
      return "register";
    }

    if (path === "/set-new-password") {
      return "set-password";
    }

    return null;
  });

  const [registrationRequests, setRegistrationRequests] = useState([]);
  const [requestsLoading, setRequestsLoading] = useState(false);
  const [requestError, setRequestError] = useState("");
  const [rejectionReason, setRejectionReason] = useState("");
  const [selectedRequestId, setSelectedRequestId] = useState(null);
  const [activeMenu, setActiveMenu] = useState("Dashboard");
  const [showUserMenu, setShowUserMenu] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [authChecking, setAuthChecking] = useState(true);
  const [currentUser, setCurrentUser] = useState(null);

  const [settings, setSettings] = useState(() => {
    try {
      return (
        JSON.parse(localStorage.getItem("nexora_settings")) || {
          emailNotifications: true,
          systemNotifications: true,
        }
      );
    } catch {
      return {
        emailNotifications: true,
        systemNotifications: true,
      };
    }
  });

  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [loginError, setLoginError] = useState("");
  const [loginLoading, setLoginLoading] = useState(false);

  const handleLogin = async (e) => {
    e.preventDefault();
    setLoginError("");
    setLoginLoading(true);

    try {
      const response = await fetch(`${API_URL}/login`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          email: loginEmail,
          password: loginPassword,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Login failed.");
      }

      const profileResponse = await fetch(`${API_URL}/me`, {
        headers: {
          Authorization: `Bearer ${data.access_token}`,
        },
      });

      const userData = await profileResponse.json();

      if (!profileResponse.ok) {
        throw new Error(userData.detail || "Could not load profile.");
      }

      localStorage.setItem("nexora_token", data.access_token);
      setCurrentUser(userData);
      setIsAuthenticated(true);
      setLoginPassword("");
    } catch (error) {
      setLoginError(error.message);
    } finally {
      setLoginLoading(false);
    }
  };

  const updateSetting = (key, value) => {
    setSettings((prev) => {
      const updatedSettings = {
        ...prev,
        [key]: value,
      };

      localStorage.setItem("nexora_settings", JSON.stringify(updatedSettings));

      return updatedSettings;
    });
  };

  const handleLogout = () => {
    localStorage.removeItem("nexora_token");
    setIsAuthenticated(false);
    setCurrentUser(null);
    setLoginEmail("");
    setLoginPassword("");
    setLoginError("");
  };

  useEffect(() => {
    const loadCurrentUser = async () => {
      const token = localStorage.getItem("nexora_token");

      if (!token) {
        setCurrentUser(null);
        setIsAuthenticated(false);
        setAuthChecking(false);
        return;
      }

      try {
        const response = await apiFetch("/me");

        if (!response.ok) {
          throw new Error("Session expired.");
        }

        const userData = await response.json();

        setCurrentUser(userData);
        setIsAuthenticated(true);
      } catch (error) {
        localStorage.removeItem("nexora_token");
        setCurrentUser(null);
        setIsAuthenticated(false);
      } finally {
        setAuthChecking(false);
      }
    };

    loadCurrentUser();
  }, []);

  // =========================
  // ESTABLISHMENTS (DROPDOWNS)
  // =========================
  const [establishments, setEstablishments] = useState([]);

  const fetchEstablishments = async () => {
    try {
      const response = await apiFetch("/establishments");
      if (!response.ok) return;
      const data = await response.json();
      setEstablishments(Array.isArray(data) ? data : []);
    } catch (error) {
      console.error("Failed to fetch establishments:", error);
    }
  };

  const getEstablishmentName = (estId) => {
    if (!estId) return "—";
    const found = establishments.find((e) => Number(e.id) === Number(estId));
    return found ? found.name : `School #${estId}`;
  };

  const formatStudentName = (student) => {
    if (!student) return "";
    const full = `${student.first_name || ""} ${student.last_name || ""}`.trim();
    return full || student.name || `Student #${student.id}`;
  };

  // =========================
  // RECENT ACTIVITY - PER USER
  // =========================
  const [activities, setActivities] = useState([]);
  const [activitiesLoadedForUser, setActivitiesLoadedForUser] = useState(null);

  const activityStorageKey = currentUser?.id
    ? `nexora_recent_activity_${currentUser.id}`
    : null;

  useEffect(() => {
    if (!activityStorageKey) {
      setActivities([]);
      setActivitiesLoadedForUser(null);
      return;
    }

    try {
      const savedActivities = JSON.parse(
        localStorage.getItem(activityStorageKey) || "[]"
      );

      setActivities(Array.isArray(savedActivities) ? savedActivities : []);
    } catch {
      setActivities([]);
    }

    setActivitiesLoadedForUser(String(currentUser.id));
  }, [activityStorageKey]);

  useEffect(() => {
    if (
      !activityStorageKey ||
      activitiesLoadedForUser !== String(currentUser?.id)
    ) {
      return;
    }

    localStorage.setItem(activityStorageKey, JSON.stringify(activities));
  }, [activities, activityStorageKey, activitiesLoadedForUser]);

  const logActivity = (type, title, description) => {
    if (!currentUser?.id) return;

    const newActivity = {
      id: Date.now(),
      type,
      title,
      description,
      date: new Date().toISOString(),
    };

    setActivities((prev) => [newActivity, ...prev].slice(0, 20));
  };

  // =========================
  // STUDENTS
  // =========================
  const [students, setStudents] = useState([]);
  const [loadingStudents, setLoadingStudents] = useState(false);
  const [studentsError, setStudentsError] = useState("");
  const [searchStudent, setSearchStudent] = useState("");
  const [showStudentForm, setShowStudentForm] = useState(false);
  const [savingStudent, setSavingStudent] = useState(false);
  const [deletingStudentId, setDeletingStudentId] = useState(null);
  const [editingStudentId, setEditingStudentId] = useState(null);
  const [formMessage, setFormMessage] = useState("");

  const emptyStudentForm = {
    establishment_id: String(currentUser?.establishment_id ?? ""),
    first_name: "",
    last_name: "",
    birth_date: "",
    gender: "",
    class_id: "",
  };

  const [studentForm, setStudentForm] = useState(emptyStudentForm);

  // =========================
  // TEACHERS
  // =========================
  const [teachers, setTeachers] = useState([]);
  const [loadingTeachers, setLoadingTeachers] = useState(false);
  const [teachersError, setTeachersError] = useState("");
  const [searchTeacher, setSearchTeacher] = useState("");
  const [showTeacherForm, setShowTeacherForm] = useState(false);
  const [savingTeacher, setSavingTeacher] = useState(false);
  const [deletingTeacherId, setDeletingTeacherId] = useState(null);
  const [editingTeacherId, setEditingTeacherId] = useState(null);
  const [teacherFormMessage, setTeacherFormMessage] = useState("");

  const emptyTeacherForm = {
    establishment_id: String(currentUser?.establishment_id ?? ""),
    first_name: "",
    last_name: "",
    email: "",
  };

  const [teacherForm, setTeacherForm] = useState(emptyTeacherForm);

  // =========================
  // CLASSES
  // =========================
  const [classes, setClasses] = useState([]);
  const [loadingClasses, setLoadingClasses] = useState(false);
  const [classesError, setClassesError] = useState("");
  const [searchClass, setSearchClass] = useState("");
  const [showClassForm, setShowClassForm] = useState(false);
  const [savingClass, setSavingClass] = useState(false);
  const [deletingClassId, setDeletingClassId] = useState(null);
  const [editingClassId, setEditingClassId] = useState(null);
  const [classFormMessage, setClassFormMessage] = useState("");

  const emptyClassForm = {
    establishment_id: String(currentUser?.establishment_id ?? ""),
    name: "",
    academic_year: "2026-2027",
  };

  const [classForm, setClassForm] = useState(emptyClassForm);

  // SUBJECTS
  const [subjects, setSubjects] = useState([]);
  // =========================
  // GRADES
  // =========================
  const [grades, setGrades] = useState([]);
  const [loadingGrades, setLoadingGrades] = useState(false);
  const [gradesError, setGradesError] = useState("");
  const [searchGrade, setSearchGrade] = useState("");
  const [showGradeForm, setShowGradeForm] = useState(false);
  const [savingGrade, setSavingGrade] = useState(false);
  const [deletingGradeId, setDeletingGradeId] = useState(null);
  const [editingGradeId, setEditingGradeId] = useState(null);
  const [gradeFormMessage, setGradeFormMessage] = useState("");

  const emptyGradeForm = {
    student_id: "",
    subject_id: "",
    teacher_id: "",
    score: "",
    exam_date: "",
  };

  const [gradeForm, setGradeForm] = useState(emptyGradeForm);
  const [loadingSubjects, setLoadingSubjects] = useState(false);
  const [subjectsError, setSubjectsError] = useState("");
  const [searchSubject, setSearchSubject] = useState("");
  const [showSubjectForm, setShowSubjectForm] = useState(false);
  const [savingSubject, setSavingSubject] = useState(false);
  const [deletingSubjectId, setDeletingSubjectId] = useState(null);
  const [editingSubjectId, setEditingSubjectId] = useState(null);
  const [subjectFormMessage, setSubjectFormMessage] = useState("");
  const emptySubjectForm = {
    establishment_id: String(currentUser?.establishment_id ?? ""),
    name: "",
  };
  const [subjectForm, setSubjectForm] = useState(emptySubjectForm);

  // =========================
  // USERS AND PARENTS MANAGEMENT
  // =========================
  const [users, setUsers] = useState([]);
  const [parents, setParents] = useState([]);
  const [usersLoading, setUsersLoading] = useState(false);
  const [parentsLoading, setParentsLoading] = useState(false);
  const [usersMessage, setUsersMessage] = useState("");
  const [parentsMessage, setParentsMessage] = useState("");
  const [editingUserId, setEditingUserId] = useState(null);
  const [showUserPassword, setShowUserPassword] = useState(false);
  const [editingParentId, setEditingParentId] = useState(null);
  const [userForm, setUserForm] = useState({
    establishment_id: String(currentUser?.establishment_id ?? ""),
    full_name: "",
    email: "",
    password: "",
    role: "student",
    parent_id: "",
    student_id: "",
    teacher_id: "",
    is_active: true,
  });
  const [parentForm, setParentForm] = useState({
    establishment_id: String(currentUser?.establishment_id ?? ""),
    full_name: "",
    phone: "",
    email: "",
  });
  const [parentLinkForm, setParentLinkForm] = useState({
    parent_id: "",
    student_id: "",
  });

  useEffect(() => {
    if (!currentUser) return;
    setUserForm((previous) => ({
      ...previous,
      establishment_id: String(currentUser.establishment_id ?? ""),
    }));
    setParentForm((previous) => ({
      ...previous,
      establishment_id: String(currentUser.establishment_id ?? ""),
    }));
  }, [currentUser]);

  const fetchUsers = async () => {
    setUsersLoading(true);
    setUsersMessage("");
    try {
      const response = await apiFetch("/users");
      const data = await response.json().catch(() => []);
      if (!response.ok) throw new Error(data.detail || "Unable to load users.");
      setUsers(Array.isArray(data) ? data : []);
    } catch (error) {
      setUsersMessage(error.message || "Unable to load users.");
    } finally {
      setUsersLoading(false);
    }
  };

  const fetchParents = async () => {
    setParentsLoading(true);
    setParentsMessage("");
    try {
      const response = await apiFetch("/parents");
      const data = await response.json().catch(() => []);
      if (!response.ok) throw new Error(data.detail || "Unable to load parents.");
      setParents(Array.isArray(data) ? data : []);
    } catch (error) {
      setParentsMessage(error.message || "Unable to load parents.");
    } finally {
      setParentsLoading(false);
    }
  };

  const handleUserSubmit = async (event) => {
    event.preventDefault();
    setUsersMessage("");
    const role = userForm.role;
    const payload = {
      establishment_id: Number(userForm.establishment_id),
      full_name: userForm.full_name.trim(),
      email: userForm.email.trim().toLowerCase(),
      role,
      parent_id: role === "parent" ? Number(userForm.parent_id) : null,
      student_id: role === "student" ? Number(userForm.student_id) : null,
      teacher_id: role === "teacher" ? Number(userForm.teacher_id) : null,
    };

    if (!payload.establishment_id || !payload.full_name || !payload.email) {
      setUsersMessage("Complete all required fields.");
      return;
    }
    if (role === "parent" && !payload.parent_id) {
      setUsersMessage("Select the parent record linked to this account.");
      return;
    }
    if (role === "student" && !payload.student_id) {
      setUsersMessage("Select the student record linked to this account.");
      return;
    }
    if (role === "teacher" && !payload.teacher_id) {
      setUsersMessage("Select the teacher record linked to this account.");
      return;
    }
    if (!EMAIL_REGEX.test(payload.email)) {
      setUsersMessage("Please enter a valid email address.");
      return;
    }
    if (!editingUserId) {
      if (!userForm.password) {
        setUsersMessage("Password is required for a new account.");
        return;
      }
      if (userForm.password.length < 8) {
        setUsersMessage("Password must contain at least 8 characters.");
        return;
      }
    }

    try {
      const body = editingUserId
        ? { ...payload, is_active: Boolean(userForm.is_active) }
        : { ...payload, password: userForm.password };

      const response = await apiFetch(
        editingUserId ? `/users/${editingUserId}` : "/users",
        {
          method: editingUserId ? "PUT" : "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      );
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Unable to save user.");

      setUsersMessage(
        editingUserId
          ? "User updated successfully."
          : "User created successfully."
      );
      setEditingUserId(null);
      setShowUserPassword(false);
      setUserForm({
        establishment_id: String(currentUser?.establishment_id ?? ""),
        full_name: "",
        email: "",
        password: "",
        role: "student",
        parent_id: "",
        student_id: "",
        teacher_id: "",
        is_active: true,
      });
      await fetchUsers();
    } catch (error) {
      setUsersMessage(error.message || "Unable to save user.");
    }
  };

  const startEditUser = (user) => {
    setEditingUserId(user.id);
    setUserForm({
      establishment_id: String(user.establishment_id ?? ""),
      full_name: user.full_name || "",
      email: user.email || "",
      password: "",
      role: user.role || "student",
      parent_id: user.parent_id ? String(user.parent_id) : "",
      student_id: user.student_id ? String(user.student_id) : "",
      teacher_id: user.teacher_id ? String(user.teacher_id) : "",
      is_active: Boolean(user.is_active),
    });
    setUsersMessage("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleDeleteUser = async (id) => {
    if (!window.confirm("Delete this user account?")) return;
    setUsersMessage("");
    try {
      const response = await apiFetch(`/users/${id}`, { method: "DELETE" });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Unable to delete user.");
      setUsersMessage("User deleted successfully.");
      await fetchUsers();
    } catch (error) {
      setUsersMessage(error.message || "Unable to delete user.");
    }
  };

  const handleParentSubmit = async (event) => {
    event.preventDefault();
    setParentsMessage("");
    const payload = {
      establishment_id: Number(parentForm.establishment_id),
      full_name: parentForm.full_name.trim(),
      phone: parentForm.phone.trim() || null,
      email: parentForm.email.trim().toLowerCase() || null,
    };
    if (!payload.establishment_id || !payload.full_name) {
      setParentsMessage("Establishment and parent full name are required.");
      return;
    }
    try {
      const response = await apiFetch(
        editingParentId ? `/parents/${editingParentId}` : "/parents",
        {
          method: editingParentId ? "PUT" : "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }
      );
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Unable to save parent.");
      setParentsMessage(
        editingParentId
          ? "Parent updated successfully."
          : "Parent created successfully."
      );
      setEditingParentId(null);
      setParentForm({
        establishment_id: String(currentUser?.establishment_id ?? ""),
        full_name: "",
        phone: "",
        email: "",
      });
      await fetchParents();
    } catch (error) {
      setParentsMessage(error.message || "Unable to save parent.");
    }
  };

  const startEditParent = (parent) => {
    setEditingParentId(parent.id);
    setParentForm({
      establishment_id: String(parent.establishment_id ?? ""),
      full_name: parent.full_name || "",
      phone: parent.phone || "",
      email: parent.email || "",
    });
    setParentsMessage("");
  };

  const handleDeleteParent = async (id) => {
    if (!window.confirm("Delete this parent record?")) return;
    setParentsMessage("");
    try {
      const response = await apiFetch(`/parents/${id}`, { method: "DELETE" });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Unable to delete parent.");
      setParentsMessage("Parent deleted successfully.");
      await fetchParents();
    } catch (error) {
      setParentsMessage(error.message || "Unable to delete parent.");
    }
  };

  const handleParentStudentLink = async (event) => {
    event.preventDefault();
    setParentsMessage("");
    if (!parentLinkForm.parent_id || !parentLinkForm.student_id) {
      setParentsMessage("Choose both a parent and a student.");
      return;
    }
    try {
      const response = await apiFetch("/parent-students", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          parent_id: Number(parentLinkForm.parent_id),
          student_id: Number(parentLinkForm.student_id),
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok)
        throw new Error(data.detail || "Unable to link parent and student.");
      setParentsMessage("Parent linked to student successfully.");
      setParentLinkForm({ parent_id: "", student_id: "" });
    } catch (error) {
      setParentsMessage(error.message || "Unable to link parent and student.");
    }
  };

  const allMenuItems = [
    { name: "Dashboard", icon: "⌂" },
    { name: "Demandes d'inscription", icon: "📩" },
    { name: "Users", icon: "♙" },
    { name: "Parents", icon: "♧" },
    { name: "Students", icon: "♙" },
    { name: "Teachers", icon: "♧" },
    { name: "Classes", icon: "▤" },
    { name: "Subjects", icon: "▣" },
    { name: "Grades", icon: "▥" },
    { name: "Attendance", icon: "◷" },
    { name: "Schedules", icon: "▦" },
    { name: "Homeworks", icon: "✎" },
    { name: "Assessments", icon: "◉" },
    { name: "Calendar", icon: "▦" },
    { name: "Fees & Payments", icon: "$" },
  ];

  const roleMenuAccess = {
    super_admin: [
      "Dashboard",
      "My Profile",
      "Settings",
      "Demandes d'inscription",
      "Users",
      "Parents",
      "Students",
      "Teachers",
      "Classes",
      "Subjects",
      "Grades",
      "Attendance",
      "Schedules",
      "Homeworks",
      "Assessments",
      "Calendar",
      "Fees & Payments",
    ],

    admin: [
      "Dashboard",
      "My Profile",
      "Settings",
      "Users",
      "Parents",
      "Students",
      "Teachers",
      "Classes",
      "Subjects",
      "Grades",
      "Attendance",
      "Schedules",
      "Homeworks",
      "Assessments",
      "Calendar",
      "Fees & Payments",
    ],

    teacher: [
      "Dashboard",
      "My Profile",
      "Settings",
      "Students",
      "Classes",
      "Subjects",
      "Grades",
      "Attendance",
      "Schedules",
      "Homeworks",
      "Assessments",
      "Calendar",
    ],

    student: [
      "Dashboard",
      "My Profile",
      "Settings",
      "Grades",
      "Attendance",
      "Schedules",
      "Homeworks",
      "Assessments",
      "Calendar",
    ],

    parent: [
      "Dashboard",
      "My Profile",
      "Settings",
      "Grades",
      "Attendance",
      "Schedules",
      "Homeworks",
      "Assessments",
      "Calendar",
    ],
  };

  const userRole = String(currentUser?.role || "").toLowerCase();

  const menuItems = allMenuItems.filter((item) =>
    (roleMenuAccess[userRole] || []).includes(item.name)
  );

  useEffect(() => {
    const allowedPages = roleMenuAccess[userRole] || [];

    if (!allowedPages.includes(activeMenu)) {
      setActiveMenu("Dashboard");
    }
  }, [userRole, activeMenu]);

  // =========================
  // ATTENDANCE
  // =========================
  const [attendance, setAttendance] = useState([]);
  const [schedules, setSchedules] = useState([]);
  const [loadingSchedules, setLoadingSchedules] = useState(false);
  const [schedulesError, setSchedulesError] = useState("");
  const [showScheduleForm, setShowScheduleForm] = useState(false);
  const [editingScheduleId, setEditingScheduleId] = useState(null);

  const [newSchedule, setNewSchedule] = useState({
    class_id: "",
    subject_id: "",
    teacher_id: "",
    day_of_week: "Monday",
    start_time: "",
    end_time: "",
  });
  const [loadingAttendance, setLoadingAttendance] = useState(false);
  const [attendanceError, setAttendanceError] = useState("");
  const [searchAttendance, setSearchAttendance] = useState("");
  const [showAttendanceForm, setShowAttendanceForm] = useState(false);
  const [savingAttendance, setSavingAttendance] = useState(false);
  const [deletingAttendanceId, setDeletingAttendanceId] = useState(null);
  const [editingAttendanceId, setEditingAttendanceId] = useState(null);
  const [attendanceFormMessage, setAttendanceFormMessage] = useState("");

  const emptyAttendanceForm = {
    student_id: "",
    attendance_date: "",
    status: "Present",
    justification: "",
  };

  const [attendanceForm, setAttendanceForm] = useState(emptyAttendanceForm);

  // =========================
  // FEES
  // =========================
  const [fees, setFees] = useState([]);
  const [loadingFees, setLoadingFees] = useState(false);
  const [feesError, setFeesError] = useState("");
  const [searchFee, setSearchFee] = useState("");
  const [showFeeForm, setShowFeeForm] = useState(false);
  const [savingFee, setSavingFee] = useState(false);
  const [deletingFeeId, setDeletingFeeId] = useState(null);
  const [editingFeeId, setEditingFeeId] = useState(null);
  const [feeFormMessage, setFeeFormMessage] = useState("");

  const emptyFeeForm = {
    establishment_id: String(currentUser?.establishment_id ?? ""),
    name: "",
    amount: "",
  };

  const [feeForm, setFeeForm] = useState(emptyFeeForm);

  useEffect(() => {
    if (!currentUser) return;

    const schoolId = String(currentUser.establishment_id ?? "");

    setStudentForm((previous) => ({ ...previous, establishment_id: schoolId }));
    setTeacherForm((previous) => ({ ...previous, establishment_id: schoolId }));
    setClassForm((previous) => ({ ...previous, establishment_id: schoolId }));
    setSubjectForm((previous) => ({ ...previous, establishment_id: schoolId }));
    setFeeForm((previous) => ({ ...previous, establishment_id: schoolId }));
  }, [currentUser]);

  // =========================
  // PAYMENTS
  // =========================
  const [payments, setPayments] = useState([]);
  const [loadingPayments, setLoadingPayments] = useState(false);
  const [paymentsError, setPaymentsError] = useState("");
  const [searchPayment, setSearchPayment] = useState("");
  const [showPaymentForm, setShowPaymentForm] = useState(false);
  const [savingPayment, setSavingPayment] = useState(false);
  const [deletingPaymentId, setDeletingPaymentId] = useState(null);
  const [editingPaymentId, setEditingPaymentId] = useState(null);
  const [paymentFormMessage, setPaymentFormMessage] = useState("");

  const emptyPaymentForm = {
    student_id: "",
    fee_id: "",
    amount: "",
    payment_date: new Date().toISOString().slice(0, 10),
    status: "paid",
  };

  const [paymentForm, setPaymentForm] = useState(emptyPaymentForm);

  // =========================
  // HOMEWORKS
  // =========================
  const [homeworks, setHomeworks] = useState([]);
  const [loadingHomeworks, setLoadingHomeworks] = useState(false);
  const [homeworksError, setHomeworksError] = useState("");
  const [showHomeworkForm, setShowHomeworkForm] = useState(false);
  const [editingHomeworkId, setEditingHomeworkId] = useState(null);
  const [savingHomework, setSavingHomework] = useState(false);
  const [homeworkMessage, setHomeworkMessage] = useState("");
  const emptyHomeworkForm = {
    class_id: "",
    subject_id: "",
    title: "",
    instructions: "",
    deadline: "",
  };
  const [homeworkForm, setHomeworkForm] = useState(emptyHomeworkForm);

  // =========================
  // ASSESSMENTS
  // =========================
  const [assessments, setAssessments] = useState([]);
  const [loadingAssessments, setLoadingAssessments] = useState(false);
  const [assessmentsError, setAssessmentsError] = useState("");
  const [showAssessmentForm, setShowAssessmentForm] = useState(false);
  const [editingAssessmentId, setEditingAssessmentId] = useState(null);
  const [savingAssessment, setSavingAssessment] = useState(false);
  const [assessmentMessage, setAssessmentMessage] = useState("");
  const emptyAssessmentForm = {
    class_id: "",
    subject_id: "",
    title: "",
    assessment_type: "control",
    scheduled_at: "",
    duration_minutes: "",
    description: "",
  };
  const [assessmentForm, setAssessmentForm] = useState(emptyAssessmentForm);

  // =========================
  // CALENDAR
  // =========================
  const [calendarEvents, setCalendarEvents] = useState([]);
  const [loadingCalendar, setLoadingCalendar] = useState(false);
  const [calendarError, setCalendarError] = useState("");

  const canManageSchool = ["admin", "super_admin"].includes(currentUser?.role);
  const canManageAcademic = ["admin", "super_admin", "teacher"].includes(
    currentUser?.role
  );

  const isTeacher = currentUser?.role === "teacher";
  const isStudent = currentUser?.role === "student";
  const isParent = currentUser?.role === "parent";
  const isAdmin = ["admin", "super_admin"].includes(currentUser?.role);

  // =========================
  // GET STUDENTS
  // =========================
  const fetchStudents = () => {
    setLoadingStudents(true);
    setStudentsError("");

    apiFetch("/students")
      .then((response) => {
        if (!response.ok) throw new Error("Failed to fetch students");
        return response.json();
      })
      .then((data) => setStudents(data))
      .catch((error) => setStudentsError(error.message))
      .finally(() => setLoadingStudents(false));
  };

  // =========================
  // GET TEACHERS
  // =========================
  const fetchTeachers = () => {
    setLoadingTeachers(true);
    setTeachersError("");

    apiFetch("/teachers")
      .then((response) => {
        if (!response.ok) throw new Error("Failed to fetch teachers");
        return response.json();
      })
      .then((data) => setTeachers(data))
      .catch((error) => setTeachersError(error.message))
      .finally(() => setLoadingTeachers(false));
  };

  // =========================
  // GET CLASSES
  // =========================
  const fetchClasses = () => {
    setLoadingClasses(true);
    setClassesError("");

    apiFetch("/classes")
      .then((response) => {
        if (!response.ok) throw new Error("Failed to fetch classes");
        return response.json();
      })
      .then((data) => setClasses(data))
      .catch((error) => setClassesError(error.message))
      .finally(() => setLoadingClasses(false));
  };

  // GET SUBJECTS
  const fetchSubjects = () => {
    setLoadingSubjects(true);
    setSubjectsError("");

    apiFetch("/subjects")
      .then((response) => {
        if (!response.ok) throw new Error("Failed to fetch subjects");
        return response.json();
      })
      .then((data) => setSubjects(data))
      .catch((error) => setSubjectsError(error.message))
      .finally(() => setLoadingSubjects(false));
  };

  // =========================
  // FETCH GRADES
  // =========================
  const fetchGrades = async () => {
    setLoadingGrades(true);
    setGradesError("");

    try {
      const response = await apiFetch("/grades");

      if (!response.ok) {
        throw new Error("Failed to fetch grades");
      }

      const data = await response.json();
      setGrades(data);
    } catch (error) {
      console.error(error);
      setGradesError("Unable to load grades.");
    } finally {
      setLoadingGrades(false);
    }
  };

  // =========================
  // SCHEDULES
  // =========================
  const fetchSchedules = async () => {
    setLoadingSchedules(true);
    setSchedulesError("");

    try {
      const response = await apiFetch("/schedules");

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to fetch schedules.");
      }

      const data = await response.json();
      setSchedules(data);
    } catch (error) {
      console.error("Schedules error:", error);
      setSchedulesError(error.message || "Unable to load schedules.");
    } finally {
      setLoadingSchedules(false);
    }
  };

  const addSchedule = async () => {
    try {
      const start = newSchedule.start_time;
      const end = newSchedule.end_time;

      if (!start || !end) {
        alert("Please select Start Time and End Time.");
        return;
      }

      const startMinutes =
        Number(start.split(":")[0]) * 60 + Number(start.split(":")[1]);

      const endMinutes =
        Number(end.split(":")[0]) * 60 + Number(end.split(":")[1]);

      if (endMinutes - startMinutes < 60) {
        alert("A lesson must last at least 1 hour.");
        return;
      }

      const conflict = schedules.find((s) => {
        if (editingScheduleId && s.id === editingScheduleId) {
          return false;
        }

        if (s.day_of_week !== newSchedule.day_of_week) {
          return false;
        }

        const sameClass = Number(s.class_id) === Number(newSchedule.class_id);

        const sameTeacher =
          newSchedule.teacher_id &&
          Number(s.teacher_id) === Number(newSchedule.teacher_id);

        const existingStart =
          Number(s.start_time.split(":")[0]) * 60 +
          Number(s.start_time.split(":")[1]);

        const existingEnd =
          Number(s.end_time.split(":")[0]) * 60 +
          Number(s.end_time.split(":")[1]);

        const timeOverlap =
          startMinutes < existingEnd && endMinutes > existingStart;

        return timeOverlap && (sameClass || sameTeacher);
      });

      if (conflict) {
        alert(
          "Schedule conflict! The class or teacher already has a lesson during this time."
        );
        return;
      }

      const isEditing = editingScheduleId !== null;

      const endpoint = isEditing
        ? `/schedules/${editingScheduleId}`
        : "/schedules";

      const response = await apiFetch(endpoint, {
        method: isEditing ? "PUT" : "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          ...newSchedule,
          class_id: Number(newSchedule.class_id),
          subject_id: Number(newSchedule.subject_id),
          teacher_id: newSchedule.teacher_id
            ? Number(newSchedule.teacher_id)
            : null,
        }),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail || "Failed to save schedule")
        );
      }

      await fetchSchedules();

      setShowScheduleForm(false);
      setEditingScheduleId(null);

      setNewSchedule({
        class_id: "",
        subject_id: "",
        teacher_id: "",
        day_of_week: "Monday",
        start_time: "",
        end_time: "",
      });

      alert(
        isEditing
          ? "Lesson updated successfully!"
          : "Lesson added successfully!"
      );
    } catch (error) {
      console.error(error);
      alert(error.message || "Failed to save lesson.");
    }
  };

  const editSchedule = (schedule) => {
    setEditingScheduleId(schedule.id);

    setNewSchedule({
      class_id: String(schedule.class_id),
      subject_id: String(schedule.subject_id),
      teacher_id: schedule.teacher_id ? String(schedule.teacher_id) : "",
      day_of_week: schedule.day_of_week,
      start_time: schedule.start_time,
      end_time: schedule.end_time,
    });

    setShowScheduleForm(true);
  };

  const deleteSchedule = async (scheduleId) => {
    if (!window.confirm("Are you sure you want to delete this lesson?")) {
      return;
    }

    try {
      const response = await apiFetch(`/schedules/${scheduleId}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail || "Failed to delete schedule")
        );
      }

      await fetchSchedules();
    } catch (error) {
      console.error(error);
      alert(error.message || "Failed to delete lesson.");
    }
  };

  // =========================
  // FETCH FEES
  // =========================
  const fetchFees = async () => {
    setLoadingFees(true);
    setFeesError("");

    try {
      const response = await apiFetch("/fees");

      if (!response.ok) {
        throw new Error("Failed to fetch fees");
      }

      const data = await response.json();
      setFees(data);
    } catch (error) {
      console.error(error);
      setFeesError("Unable to load fees.");
    } finally {
      setLoadingFees(false);
    }
  };

  // =========================
  // FETCH PAYMENTS
  // =========================
  const fetchPayments = async () => {
    setLoadingPayments(true);
    setPaymentsError("");

    try {
      const response = await apiFetch("/payments");

      if (!response.ok) {
        throw new Error("Failed to fetch payments");
      }

      const data = await response.json();
      setPayments(data);
    } catch (error) {
      console.error(error);
      setPaymentsError("Unable to load payments.");
    } finally {
      setLoadingPayments(false);
    }
  };

  // =========================
  // FETCH HOMEWORKS
  // =========================
  const fetchHomeworks = async () => {
    setLoadingHomeworks(true);
    setHomeworksError("");
    try {
      const response = await apiFetch("/homeworks");
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to fetch homeworks.");
      }
      setHomeworks(await response.json());
    } catch (error) {
      setHomeworksError(error.message || "Unable to load homeworks.");
    } finally {
      setLoadingHomeworks(false);
    }
  };

  // =========================
  // FETCH ASSESSMENTS
  // =========================
  const fetchAssessments = async () => {
    setLoadingAssessments(true);
    setAssessmentsError("");
    try {
      const response = await apiFetch("/assessments");
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to fetch assessments.");
      }
      setAssessments(await response.json());
    } catch (error) {
      setAssessmentsError(error.message || "Unable to load assessments.");
    } finally {
      setLoadingAssessments(false);
    }
  };

  // =========================
  // FETCH CALENDAR
  // =========================
  const fetchCalendar = async () => {
    setLoadingCalendar(true);
    setCalendarError("");
    try {
      const response = await apiFetch("/calendar");
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to fetch calendar.");
      }
      const data = await response.json();
      setCalendarEvents(Array.isArray(data.events) ? data.events : []);
    } catch (error) {
      setCalendarError(error.message || "Unable to load calendar.");
    } finally {
      setLoadingCalendar(false);
    }
  };

  // =========================
  // FETCH ATTENDANCE
  // =========================
  const fetchAttendance = async () => {
    setLoadingAttendance(true);
    setAttendanceError("");

    try {
      const response = await apiFetch("/attendance");

      if (!response.ok) {
        throw new Error("Failed to fetch attendance");
      }

      const data = await response.json();
      setAttendance(data);
    } catch (error) {
      console.error(error);
      setAttendanceError("Unable to load attendance.");
    } finally {
      setLoadingAttendance(false);
    }
  };

  // =========================
  // ATTENDANCE HANDLERS
  // =========================
  const handleAttendanceChange = (e) => {
    const { name, value } = e.target;

    setAttendanceForm((prev) => ({
      ...prev,
      [name]: value,
    }));
  };

  const handleAddAttendance = () => {
    setEditingAttendanceId(null);
    setAttendanceForm(emptyAttendanceForm);
    setAttendanceFormMessage("");
    setShowAttendanceForm(true);
  };

  const handleEditAttendance = (item) => {
    setEditingAttendanceId(item.id);

    setAttendanceForm({
      student_id: String(item.student_id),
      attendance_date: item.attendance_date,
      status: item.status,
      justification: item.justification || "",
    });

    setAttendanceFormMessage("");
    setShowAttendanceForm(true);
  };

  const handleCancelAttendanceForm = () => {
    setShowAttendanceForm(false);
    setEditingAttendanceId(null);
    setAttendanceForm(emptyAttendanceForm);
    setAttendanceFormMessage("");
  };

  const handleUpdateAttendance = async (e) => {
    e.preventDefault();
    setSavingAttendance(true);
    setAttendanceFormMessage("");

    const payload = {
      student_id: Number(attendanceForm.student_id),
      attendance_date: attendanceForm.attendance_date,
      status: attendanceForm.status,
      justification: attendanceForm.justification.trim() || null,
    };

    try {
      const endpoint = editingAttendanceId
        ? `/attendance/${editingAttendanceId}`
        : "/attendance";

      const response = await apiFetch(endpoint, {
        method: editingAttendanceId ? "PUT" : "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail)
        );
      }

      await fetchAttendance();

      setShowAttendanceForm(false);
      setEditingAttendanceId(null);
      setAttendanceForm(emptyAttendanceForm);
      setAttendanceFormMessage("");
    } catch (error) {
      console.error(error);
      setAttendanceFormMessage(error.message || "Failed to save attendance.");
    } finally {
      setSavingAttendance(false);
    }
  };

  const handleDeleteAttendance = async (id) => {
    if (
      !window.confirm("Are you sure you want to delete this attendance record?")
    ) {
      return;
    }

    setDeletingAttendanceId(id);

    try {
      const response = await apiFetch(`/attendance/${id}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail || "Failed to delete attendance")
        );
      }

      await fetchAttendance();
    } catch (error) {
      console.error(error);
      setAttendanceFormMessage(
        error.message || "Unable to delete attendance."
      );
    } finally {
      setDeletingAttendanceId(null);
    }
  };

  const filteredAttendance = attendance.filter((item) => {
    const student = students.find(
      (s) => Number(s.id) === Number(item.student_id)
    );

    const studentName = student
      ? `${student.first_name || ""} ${student.last_name || ""}`.trim()
      : "";

    const search = searchAttendance.toLowerCase().trim();

    return (
      studentName.toLowerCase().includes(search) ||
      item.status.toLowerCase().includes(search) ||
      item.attendance_date.includes(search) ||
      String(item.student_id).includes(search)
    );
  });

  // =========================
  // LOAD DATA WHEN OPENING MODULE
  // =========================
  useEffect(() => {
    if (!isAuthenticated) return;

    if (currentUser?.role === "super_admin") {
      fetchEstablishments();
    }

    if (activeMenu === "Dashboard") {
      fetchStudents();
      fetchTeachers();
      fetchClasses();
      fetchAttendance();
      fetchSubjects();
      fetchGrades();
      fetchSchedules();
    }
    if (activeMenu === "Users") {
      fetchUsers();
      fetchParents();
      fetchStudents();
      fetchTeachers();
    }
    if (activeMenu === "Parents") {
      fetchParents();
      fetchStudents();
    }
    if (activeMenu === "Students") {
      fetchStudents();
      fetchClasses();
    }
    if (activeMenu === "Teachers") fetchTeachers();
    if (activeMenu === "Classes") fetchClasses();
    if (activeMenu === "Subjects") fetchSubjects();
    if (activeMenu === "Grades") {
      fetchGrades();
      fetchStudents();
      fetchSubjects();
      fetchTeachers();
    }
    if (activeMenu === "Attendance") {
      fetchAttendance();
      fetchStudents();
    }
    if (activeMenu === "Fees & Payments") {
      fetchFees();
      fetchPayments();
      fetchStudents();
    }
    if (activeMenu === "Schedules") {
      fetchSchedules();
      fetchClasses();
      fetchSubjects();
      fetchTeachers();
      fetchStudents();
    }
    if (activeMenu === "Homeworks") {
      fetchHomeworks();
      fetchClasses();
      fetchSubjects();
    }
    if (activeMenu === "Assessments") {
      fetchAssessments();
      fetchClasses();
      fetchSubjects();
    }
    if (activeMenu === "Calendar") {
      fetchCalendar();
      fetchClasses();
      fetchSubjects();
    }
  }, [activeMenu, isAuthenticated, currentUser?.role]);

  const fetchRegistrationRequests = async () => {
    setRequestsLoading(true);
    setRequestError("");

    try {
      const token = localStorage.getItem("nexora_token");

      const response = await fetch(
        `${API_URL}/super-admin/registration-requests`,
        {
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      const data = await response.json().catch(() => []);

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Could not load registration requests."
        );
      }

      setRegistrationRequests(data);
    } catch (error) {
      setRequestError(error.message);
    } finally {
      setRequestsLoading(false);
    }
  };

  useEffect(() => {
    if (
      !isAuthenticated ||
      currentUser?.role !== "super_admin" ||
      activeMenu !== "Demandes d'inscription"
    ) {
      return;
    }

    fetchRegistrationRequests();
  }, [isAuthenticated, currentUser, activeMenu]);

  const handleAcceptRegistration = async (requestId) => {
    const confirmed = window.confirm(
      "Are you sure you want to accept this school registration?"
    );

    if (!confirmed) return;

    try {
      const token = localStorage.getItem("nexora_token");

      const response = await fetch(
        `${API_URL}/super-admin/registration-requests/${requestId}/accept`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Could not accept this request."
        );
      }

      setRegistrationRequests((previous) =>
        previous.map((request) =>
          request.id === requestId
            ? { ...request, status: "accepted" }
            : request
        )
      );

      window.alert(
        data.email_sent
          ? "Request accepted. Activation email sent."
          : "Request accepted, but the activation email was not sent."
      );
    } catch (error) {
      window.alert(error.message);
    }
  };

  const handleResendActivation = async (requestId) => {
    const confirmed = window.confirm(
      "Send a new activation email to this school's administrator? Any previous link will stop working."
    );

    if (!confirmed) return;

    try {
      const token = localStorage.getItem("nexora_token");

      const response = await fetch(
        `${API_URL}/super-admin/registration-requests/${requestId}/resend-activation`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Could not resend the activation email."
        );
      }

      window.alert(
        data.email_sent
          ? "New activation email sent."
          : "A new link was created, but the email was not sent. Check the Brevo settings."
      );
    } catch (error) {
      window.alert(error.message);
    }
  };

  const handleRejectRegistration = async () => {
    if (!selectedRequestId) return;

    try {
      const token = localStorage.getItem("nexora_token");

      const response = await fetch(
        `${API_URL}/super-admin/registration-requests/${selectedRequestId}/reject`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            reason: rejectionReason,
          }),
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Could not reject this request."
        );
      }

      setRegistrationRequests((previous) =>
        previous.map((request) =>
          request.id === selectedRequestId
            ? {
                ...request,
                status: "rejected",
                rejection_reason: rejectionReason || null,
              }
            : request
        )
      );

      setSelectedRequestId(null);
      setRejectionReason("");

      window.alert(
        data.email_sent
          ? "Request rejected. Notification email sent."
          : "Request rejected, but notification email was not sent."
      );
    } catch (error) {
      window.alert(error.message);
    }
  };

  // DASHBOARD STATISTICS
  const now = new Date();
  const today = [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, "0"),
    String(now.getDate()).padStart(2, "0"),
  ].join("-");
  const todayAttendance = attendance.filter(
    (item) => item.attendance_date === today
  );
  const attendedToday = todayAttendance.filter(
    (item) => item.status === "Present" || item.status === "Late"
  ).length;
  const attendanceRate =
    todayAttendance.length > 0
      ? ((attendedToday / todayAttendance.length) * 100).toFixed(1)
      : null;

  // FEES & PAYMENTS STATISTICS
  const totalFees = fees.reduce(
    (total, fee) => total + Number(fee.amount || 0),
    0
  );

  const totalPaid = payments
    .filter((payment) => payment.status === "paid")
    .reduce((total, payment) => total + Number(payment.amount || 0), 0);

  const totalPayments = payments.length;

  // ATTENDANCE OVERVIEW
  const presentCount = todayAttendance.filter(
    (item) => item.status === "Present"
  ).length;

  const absentCount = todayAttendance.filter(
    (item) => item.status === "Absent"
  ).length;

  const lateCount = todayAttendance.filter(
    (item) => item.status === "Late"
  ).length;

  const totalAttendanceToday = todayAttendance.length;

  const presentPercentage =
    totalAttendanceToday > 0
      ? Math.round((presentCount / totalAttendanceToday) * 100)
      : 0;

  const absentPercentage =
    totalAttendanceToday > 0
      ? Math.round((absentCount / totalAttendanceToday) * 100)
      : 0;

  const latePercentage =
    totalAttendanceToday > 0
      ? Math.round((lateCount / totalAttendanceToday) * 100)
      : 0;

  // TODAY'S SCHEDULE
  const dayAliases = [
    ["sunday", "sun", "dimanche"],
    ["monday", "mon", "lundi"],
    ["tuesday", "tue", "tues", "mardi"],
    ["wednesday", "wed", "mercredi"],
    ["thursday", "thu", "thur", "thurs", "jeudi"],
    ["friday", "fri", "vendredi"],
    ["saturday", "sat", "samedi"],
  ];

  const todayAliases = dayAliases[new Date().getDay()];

  const todaySchedules = schedules
    .filter((schedule) =>
      todayAliases.includes(
        String(schedule.day_of_week || "").trim().toLowerCase()
      )
    )
    .sort((a, b) =>
      String(a.start_time || "").localeCompare(String(b.start_time || ""))
    );

  // =========================
  // STUDENT FORM INPUTS
  // =========================
  const handleStudentChange = (e) => {
    const { name, value } = e.target;
    setStudentForm((prev) => ({
      ...prev,
      [name]: value,
      ...(name === "establishment_id" ? { class_id: "" } : {}),
    }));
  };

  const handleAddStudent = async (e) => {
    e.preventDefault();
    setSavingStudent(true);
    setFormMessage("");

    const newStudent = {
      establishment_id: Number(studentForm.establishment_id),
      first_name: studentForm.first_name.trim(),
      last_name: studentForm.last_name.trim(),
      birth_date: studentForm.birth_date || null,
      gender: studentForm.gender || null,
      class_id: studentForm.class_id ? Number(studentForm.class_id) : null,
    };

    try {
      const response = await apiFetch("/students", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newStudent),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to add student");
      }

      setFormMessage("Student added successfully!");
      logActivity(
        "Student",
        "Student Added",
        `${newStudent.first_name} ${newStudent.last_name} was added successfully`
      );
      setShowStudentForm(false);
      setStudentForm(emptyStudentForm);
      fetchStudents();
    } catch (error) {
      setFormMessage(error.message);
    } finally {
      setSavingStudent(false);
    }
  };

  const handleEditStudent = (student) => {
    setEditingStudentId(student.id);
    setStudentForm({
      establishment_id: String(
        student.establishment_id ?? currentUser?.establishment_id ?? ""
      ),
      first_name: student.first_name || "",
      last_name: student.last_name || "",
      birth_date: student.birth_date || "",
      gender: student.gender || "",
      class_id: student.class_id != null ? String(student.class_id) : "",
    });
    setShowStudentForm(true);
    setFormMessage("");
  };

  const handleUpdateStudent = async (e) => {
    e.preventDefault();
    setSavingStudent(true);
    setFormMessage("");

    const updatedStudent = {
      establishment_id: Number(studentForm.establishment_id),
      first_name: studentForm.first_name.trim(),
      last_name: studentForm.last_name.trim(),
      birth_date: studentForm.birth_date || null,
      gender: studentForm.gender || null,
      class_id: studentForm.class_id ? Number(studentForm.class_id) : null,
    };

    try {
      const response = await apiFetch(`/students/${editingStudentId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updatedStudent),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to update student");
      }

      setFormMessage("Student updated successfully!");
      setShowStudentForm(false);
      setEditingStudentId(null);
      setStudentForm(emptyStudentForm);
      fetchStudents();
    } catch (error) {
      setFormMessage(error.message);
    } finally {
      setSavingStudent(false);
    }
  };

  const handleDeleteStudent = async (studentId) => {
    const confirmed = window.confirm(
      "Are you sure you want to delete this student?"
    );
    if (!confirmed) return;

    setDeletingStudentId(studentId);
    setFormMessage("");

    try {
      const response = await apiFetch(`/students/${studentId}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to delete student");
      }

      setFormMessage("Student deleted successfully!");
      fetchStudents();
    } catch (error) {
      setFormMessage(error.message);
    } finally {
      setDeletingStudentId(null);
    }
  };

  const handleCancelStudentForm = () => {
    setShowStudentForm(false);
    setEditingStudentId(null);
    setStudentForm(emptyStudentForm);
    setFormMessage("");
  };

  const filteredStudents = students.filter((student) => {
    const search = searchStudent.toLowerCase().trim();
    return (
      student.first_name?.toLowerCase().includes(search) ||
      student.last_name?.toLowerCase().includes(search) ||
      String(student.id).includes(search)
    );
  });

  // =========================
  // TEACHER FORM INPUTS
  // =========================
  const handleTeacherChange = (e) => {
    const { name, value } = e.target;
    setTeacherForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleAddTeacher = async (e) => {
    e.preventDefault();
    setSavingTeacher(true);
    setTeacherFormMessage("");

    const newTeacher = {
      establishment_id: Number(teacherForm.establishment_id),
      first_name: teacherForm.first_name.trim(),
      last_name: teacherForm.last_name.trim(),
      email: teacherForm.email.trim() || null,
    };

    try {
      const response = await apiFetch("/teachers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newTeacher),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to add teacher");
      }

      setTeacherFormMessage("Teacher added successfully!");
      setShowTeacherForm(false);
      setTeacherForm(emptyTeacherForm);
      fetchTeachers();
    } catch (error) {
      setTeacherFormMessage(error.message);
    } finally {
      setSavingTeacher(false);
    }
  };

  const handleEditTeacher = (teacher) => {
    setEditingTeacherId(teacher.id);
    setTeacherForm({
      establishment_id: String(
        teacher.establishment_id ?? currentUser?.establishment_id ?? ""
      ),
      first_name: teacher.first_name || "",
      last_name: teacher.last_name || "",
      email: teacher.email || "",
    });
    setShowTeacherForm(true);
    setTeacherFormMessage("");
  };

  const handleUpdateTeacher = async (e) => {
    e.preventDefault();
    setSavingTeacher(true);
    setTeacherFormMessage("");

    const updatedTeacher = {
      establishment_id: Number(teacherForm.establishment_id),
      first_name: teacherForm.first_name.trim(),
      last_name: teacherForm.last_name.trim(),
      email: teacherForm.email.trim() || null,
    };

    try {
      const response = await apiFetch(`/teachers/${editingTeacherId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updatedTeacher),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to update teacher");
      }

      setTeacherFormMessage("Teacher updated successfully!");
      setShowTeacherForm(false);
      setEditingTeacherId(null);
      setTeacherForm(emptyTeacherForm);
      fetchTeachers();
    } catch (error) {
      setTeacherFormMessage(error.message);
    } finally {
      setSavingTeacher(false);
    }
  };

  const handleDeleteTeacher = async (teacherId) => {
    const confirmed = window.confirm(
      "Are you sure you want to delete this teacher?"
    );
    if (!confirmed) return;

    setDeletingTeacherId(teacherId);
    setTeacherFormMessage("");

    try {
      const response = await apiFetch(`/teachers/${teacherId}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to delete teacher");
      }

      setTeacherFormMessage("Teacher deleted successfully!");
      fetchTeachers();
    } catch (error) {
      setTeacherFormMessage(error.message);
    } finally {
      setDeletingTeacherId(null);
    }
  };

  const handleCancelTeacherForm = () => {
    setShowTeacherForm(false);
    setEditingTeacherId(null);
    setTeacherForm(emptyTeacherForm);
    setTeacherFormMessage("");
  };

  const filteredTeachers = teachers.filter((teacher) => {
    const search = searchTeacher.toLowerCase().trim();
    return (
      teacher.first_name?.toLowerCase().includes(search) ||
      teacher.last_name?.toLowerCase().includes(search) ||
      teacher.email?.toLowerCase().includes(search) ||
      String(teacher.id).includes(search)
    );
  });

  // =========================
  // CLASS FORM INPUTS
  // =========================
  const handleClassChange = (e) => {
    const { name, value } = e.target;
    setClassForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleAddClass = async (e) => {
    e.preventDefault();
    setSavingClass(true);
    setClassFormMessage("");

    const newClass = {
      establishment_id: Number(classForm.establishment_id),
      name: classForm.name.trim(),
      academic_year: classForm.academic_year.trim() || null,
    };

    try {
      const response = await apiFetch("/classes", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newClass),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to add class");
      }

      setClassFormMessage("Class added successfully!");
      setShowClassForm(false);
      setEditingClassId(null);
      setClassForm(emptyClassForm);
      fetchClasses();
    } catch (error) {
      setClassFormMessage(error.message);
    } finally {
      setSavingClass(false);
    }
  };

  const handleEditClass = (schoolClass) => {
    setEditingClassId(schoolClass.id);
    setClassForm({
      establishment_id: String(
        schoolClass.establishment_id ?? currentUser?.establishment_id ?? ""
      ),
      name: schoolClass.name || "",
      academic_year: schoolClass.academic_year || "",
    });
    setShowClassForm(true);
    setClassFormMessage("");
  };

  const handleUpdateClass = async (e) => {
    e.preventDefault();
    setSavingClass(true);
    setClassFormMessage("");

    const updatedClass = {
      establishment_id: Number(classForm.establishment_id),
      name: classForm.name.trim(),
      academic_year: classForm.academic_year.trim() || null,
    };

    try {
      const response = await apiFetch(`/classes/${editingClassId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updatedClass),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to update class");
      }

      setClassFormMessage("Class updated successfully!");
      setShowClassForm(false);
      setEditingClassId(null);
      setClassForm(emptyClassForm);
      fetchClasses();
    } catch (error) {
      setClassFormMessage(error.message);
    } finally {
      setSavingClass(false);
    }
  };

  const handleDeleteClass = async (classId) => {
    const confirmed = window.confirm(
      "Are you sure you want to delete this class?"
    );
    if (!confirmed) return;

    setDeletingClassId(classId);
    setClassFormMessage("");

    try {
      const response = await apiFetch(`/classes/${classId}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to delete class");
      }

      setClassFormMessage("Class deleted successfully!");
      fetchClasses();
    } catch (error) {
      setClassFormMessage(error.message);
    } finally {
      setDeletingClassId(null);
    }
  };

  const handleCancelClassForm = () => {
    setShowClassForm(false);
    setEditingClassId(null);
    setClassForm(emptyClassForm);
    setClassFormMessage("");
  };

  const filteredClasses = classes.filter((schoolClass) => {
    const search = searchClass.toLowerCase().trim();
    return (
      String(schoolClass.id).includes(search) ||
      schoolClass.name?.toLowerCase().includes(search) ||
      schoolClass.academic_year?.toLowerCase().includes(search) ||
      getEstablishmentName(schoolClass.establishment_id)
        .toLowerCase()
        .includes(search)
    );
  });

  // =========================
  // SUBJECT HANDLERS
  // =========================
  const handleSubjectChange = (e) => {
    const { name, value } = e.target;
    setSubjectForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleAddSubject = async (e) => {
    e.preventDefault();
    setSavingSubject(true);
    setSubjectFormMessage("");

    const payload = {
      establishment_id: Number(subjectForm.establishment_id),
      name: subjectForm.name.trim(),
    };

    try {
      const response = await apiFetch("/subjects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Failed to add subject");
      }

      setSubjectFormMessage("Subject added successfully!");
      setShowSubjectForm(false);
      setEditingSubjectId(null);
      setSubjectForm(emptySubjectForm);
      fetchSubjects();
    } catch (error) {
      setSubjectFormMessage(error.message);
    } finally {
      setSavingSubject(false);
    }
  };

  const handleEditSubject = (subject) => {
    setEditingSubjectId(subject.id);
    setSubjectForm({
      establishment_id: String(
        subject.establishment_id ?? currentUser?.establishment_id ?? ""
      ),
      name: subject.name || "",
    });
    setShowSubjectForm(true);
    setSubjectFormMessage("");
  };

  const handleUpdateSubject = async (e) => {
    e.preventDefault();
    setSavingSubject(true);
    setSubjectFormMessage("");

    const payload = {
      establishment_id: Number(subjectForm.establishment_id),
      name: subjectForm.name.trim(),
    };

    try {
      const response = await apiFetch(`/subjects/${editingSubjectId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Failed to update subject");
      }

      setSubjectFormMessage("Subject updated successfully!");
      setShowSubjectForm(false);
      setEditingSubjectId(null);
      setSubjectForm(emptySubjectForm);
      fetchSubjects();
    } catch (error) {
      setSubjectFormMessage(error.message);
    } finally {
      setSavingSubject(false);
    }
  };

  const handleDeleteSubject = async (id) => {
    if (!window.confirm("Are you sure you want to delete this subject?")) {
      return;
    }

    setDeletingSubjectId(id);
    setSubjectFormMessage("");

    try {
      const response = await apiFetch(`/subjects/${id}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Failed to delete subject");
      }

      setSubjectFormMessage("Subject deleted successfully!");
      fetchSubjects();
    } catch (error) {
      setSubjectFormMessage(error.message);
    } finally {
      setDeletingSubjectId(null);
    }
  };

  const handleCancelSubjectForm = () => {
    setShowSubjectForm(false);
    setEditingSubjectId(null);
    setSubjectForm(emptySubjectForm);
    setSubjectFormMessage("");
  };

  const filteredSubjects = subjects.filter((subject) => {
    const search = searchSubject.toLowerCase().trim();

    return (
      String(subject.id).includes(search) ||
      subject.name?.toLowerCase().includes(search) ||
      getEstablishmentName(subject.establishment_id)
        .toLowerCase()
        .includes(search)
    );
  });

  // =========================
  // GRADES HANDLERS
  // =========================
  const handleGradeChange = (e) => {
    const { name, value } = e.target;
    setGradeForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleAddGrade = async (e) => {
    e.preventDefault();

    const score = Number(gradeForm.score);

    if (
      gradeForm.score === "" ||
      !Number.isFinite(score) ||
      score < 0 ||
      score > 20 ||
      Math.abs(score * 4 - Math.round(score * 4)) > 0.000001
    ) {
      setGradeFormMessage(
        "Score must be between 0 and 20, with increments of 0.25."
      );
      return;
    }

    setSavingGrade(true);
    setGradeFormMessage("");

    const payload = {
      student_id: Number(gradeForm.student_id),
      subject_id: Number(gradeForm.subject_id),
      teacher_id: gradeForm.teacher_id ? Number(gradeForm.teacher_id) : null,
      score: score,
      exam_date: gradeForm.exam_date || null,
    };

    try {
      const response = await apiFetch("/grades", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Failed to add grade");
      }

      setGradeFormMessage("Grade added successfully!");
      setShowGradeForm(false);
      setEditingGradeId(null);
      setGradeForm(emptyGradeForm);
      fetchGrades();
    } catch (error) {
      setGradeFormMessage(error.message);
    } finally {
      setSavingGrade(false);
    }
  };

  const handleEditGrade = (grade) => {
    setEditingGradeId(grade.id);

    setGradeForm({
      student_id: String(grade.student_id),
      subject_id: String(grade.subject_id),
      teacher_id: grade.teacher_id ? String(grade.teacher_id) : "",
      score: String(grade.score),
      exam_date: grade.exam_date || "",
    });

    setShowGradeForm(true);
    setGradeFormMessage("");
  };

  const handleUpdateGrade = async (e) => {
    e.preventDefault();

    const score = Number(gradeForm.score);

    if (
      gradeForm.score === "" ||
      !Number.isFinite(score) ||
      score < 0 ||
      score > 20 ||
      Math.abs(score * 4 - Math.round(score * 4)) > 0.000001
    ) {
      setGradeFormMessage(
        "Score must be between 0 and 20, with increments of 0.25."
      );
      return;
    }

    setSavingGrade(true);
    setGradeFormMessage("");

    const payload = {
      student_id: Number(gradeForm.student_id),
      subject_id: Number(gradeForm.subject_id),
      teacher_id: gradeForm.teacher_id ? Number(gradeForm.teacher_id) : null,
      score: score,
      exam_date: gradeForm.exam_date || null,
    };

    try {
      const response = await apiFetch(`/grades/${editingGradeId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Failed to update grade");
      }

      setGradeFormMessage("Grade updated successfully!");
      setShowGradeForm(false);
      setEditingGradeId(null);
      setGradeForm(emptyGradeForm);
      fetchGrades();
    } catch (error) {
      setGradeFormMessage(error.message);
    } finally {
      setSavingGrade(false);
    }
  };

  const handleDeleteGrade = async (id) => {
    if (!window.confirm("Are you sure you want to delete this grade?")) {
      return;
    }

    setDeletingGradeId(id);
    setGradeFormMessage("");

    try {
      const response = await apiFetch(`/grades/${id}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Failed to delete grade");
      }

      setGradeFormMessage("Grade deleted successfully!");
      fetchGrades();
    } catch (error) {
      setGradeFormMessage(error.message);
    } finally {
      setDeletingGradeId(null);
    }
  };

  const handleCancelGradeForm = () => {
    setShowGradeForm(false);
    setEditingGradeId(null);
    setGradeForm(emptyGradeForm);
    setGradeFormMessage("");
  };

  const filteredGrades = grades.filter((grade) => {
    const search = searchGrade.toLowerCase().trim();

    const student = students.find(
      (s) => Number(s.id) === Number(grade.student_id)
    );

    const subject = subjects.find(
      (s) => Number(s.id) === Number(grade.subject_id)
    );

    const studentName = student
      ? `${student.first_name} ${student.last_name}`.toLowerCase()
      : "";

    const subjectName = subject?.name?.toLowerCase() || "";

    return (
      String(grade.id).includes(search) ||
      String(grade.score).includes(search) ||
      studentName.includes(search) ||
      subjectName.includes(search)
    );
  });

  if (publicView === "register") {
    return <PublicSchoolRegistration />;
  }

  if (publicView === "set-password") {
    return <SetNewPasswordPage />;
  }

  if (authChecking) {
    return (
      <div className="login-container">
        <div className="login-card">
          <h2>NEXORA</h2>
          <p>Checking your session...</p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <div className="login-container">
        <form className="login-form" onSubmit={handleLogin}>
          <h1>NEXORA</h1>
          <p>Education Management System</p>

          <h2>Welcome Back</h2>

          <label>Email</label>
          <input
            type="email"
            value={loginEmail}
            onChange={(e) => setLoginEmail(e.target.value)}
            placeholder="Enter your email"
            required
          />

          <label>Password</label>
          <input
            type="password"
            value={loginPassword}
            onChange={(e) => setLoginPassword(e.target.value)}
            placeholder="Enter your password"
            required
          />

          {loginError && <p className="login-error">{loginError}</p>}

          <button type="submit" disabled={loginLoading}>
            {loginLoading ? "Signing in..." : "Sign In"}
          </button>

          <p style={{ textAlign: "center", marginTop: "18px", color: "#777" }}>
            New school?{" "}
            <button
              type="button"
              onClick={() => setPublicView("register")}
              style={{
                background: "none",
                border: "none",
                color: "#c96825",
                fontWeight: 700,
                cursor: "pointer",
                padding: 0,
              }}
            >
              Request an account
            </button>
          </p>
        </form>
      </div>
    );
  }

  // Établissement sélectionné dans GradeForm (pour filtrer les matières et enseignants correspondants)
  const selectedGradeStudent = students.find(
    (s) => Number(s.id) === Number(gradeForm.student_id)
  );
  const gradeTargetEstablishmentId =
    selectedGradeStudent?.establishment_id ?? currentUser?.establishment_id;

  return (
    <div className="app-container">
      {/* SIDEBAR */}
      <aside className="sidebar">
        <div className="logo">
          <div className="logo-icon">A</div>
          <div>
            <h2>NEXORA</h2>
            <span>Education Management</span>
          </div>
        </div>

        <p className="menu-label">MENU PRINCIPAL</p>

        <nav className="sidebar-menu">
          {menuItems.map((item) => (
            <button
              key={item.name}
              className={
                activeMenu === item.name ? "menu-item active" : "menu-item"
              }
              onClick={() => {
                setActiveMenu(item.name);
                setShowStudentForm(false);
                setEditingStudentId(null);
                setShowTeacherForm(false);
                setEditingTeacherId(null);
                setShowClassForm(false);
                setEditingClassId(null);
                setClassForm(emptyClassForm);
                setFormMessage("");
                setTeacherFormMessage("");
                setClassFormMessage("");
                setShowSubjectForm(false);
                setEditingSubjectId(null);
                setSubjectForm(emptySubjectForm);
                setSubjectFormMessage("");
              }}
            >
              <span className="menu-icon">{item.icon}</span>
              <span>{item.name}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="profile">
            <div className="profile-avatar">
              {(
                currentUser?.full_name ||
                currentUser?.name ||
                currentUser?.email ||
                "U"
              )
                .charAt(0)
                .toUpperCase()}
            </div>

            <div className="profile-info">
              <strong>
                {currentUser?.full_name ||
                  currentUser?.name ||
                  currentUser?.email ||
                  "User"}
              </strong>

              <span>
                {(currentUser?.role || "user")
                  .replace(/_/g, " ")
                  .replace(/\b\w/g, (char) => char.toUpperCase())}
              </span>
            </div>
          </div>
        </div>
      </aside>

      {/* MAIN CONTENT */}
      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">
            <span>NEXORA</span>
            <span>/</span>
            <strong>{activeMenu}</strong>
          </div>

          <div className="topbar-right">
            <div className="status-badge">
              <span className="status-dot"></span>
              System online
            </div>

            <div
              className="top-avatar"
              onClick={() => setShowUserMenu(!showUserMenu)}
              style={{ cursor: "pointer" }}
            >
              AD
            </div>
            {showUserMenu && (
              <div className="user-menu">
                <button
                  onClick={() => {
                    setActiveMenu("My Profile");
                    setShowUserMenu(false);
                  }}
                >
                  My Profile
                </button>

                <button
                  onClick={() => {
                    setActiveMenu("Settings");
                    setShowUserMenu(false);
                  }}
                >
                  Settings
                </button>

                <button onClick={handleLogout}>Logout</button>
              </div>
            )}
          </div>
        </header>

        <div className="page-content">
          {/* DASHBOARD */}
          {activeMenu === "Dashboard" && (
            <>
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>

                  <h1>
                    {isAdmin
                      ? "Welcome to NEXORA 👋"
                      : isTeacher
                      ? "Welcome to your Teaching Space 👋"
                      : isStudent
                      ? "Welcome to your Learning Space 👋"
                      : "Welcome to your Family Space 👋"}
                  </h1>

                  <p className="welcome-description">
                    {isAdmin
                      ? "Manage your educational institution from one centralized platform."
                      : isTeacher
                      ? "Manage your classes, students, grades and academic activities."
                      : isStudent
                      ? "Follow your grades, homework and school schedule."
                      : "Follow your children's academic progress and school activities."}
                  </p>
                </div>

                <div className="date-card">
                  <span>📅</span>
                  <div>
                    <strong>Academic Year</strong>
                    <p>2026 – 2027</p>
                  </div>
                </div>
              </div>

              {isAdmin && (
                <section className="stats-grid">
                  <div className="stat-card">
                    <div className="stat-top">
                      <span>Total Students</span>
                      <div className="stat-icon blue">♙</div>
                    </div>
                    <h2>{students.length.toLocaleString()}</h2>
                    <p className="stat-footer">Registered students</p>
                  </div>

                  <div className="stat-card">
                    <div className="stat-top">
                      <span>Total Teachers</span>
                      <div className="stat-icon purple">♧</div>
                    </div>
                    <h2>{teachers.length.toLocaleString()}</h2>
                    <p className="stat-footer">Teaching staff</p>
                  </div>

                  <div className="stat-card">
                    <div className="stat-top">
                      <span>Total Classes</span>
                      <div className="stat-icon orange">▤</div>
                    </div>
                    <h2>{classes.length.toLocaleString()}</h2>
                    <p className="stat-footer">Active classrooms</p>
                  </div>

                  <div className="stat-card">
                    <div className="stat-top">
                      <span>Attendance</span>
                      <div className="stat-icon green">◷</div>
                    </div>
                    <h2>
                      {attendanceRate !== null ? `${attendanceRate}%` : "—"}
                    </h2>
                    <p className="stat-footer">Today's attendance</p>
                  </div>
                </section>
              )}

              {isTeacher && (
                <section className="stats-grid">
                  <div className="stat-card">
                    <div className="stat-top">
                      <span>My Classes</span>
                      <div className="stat-icon orange">▤</div>
                    </div>
                    <h2>{classes.length.toLocaleString()}</h2>
                    <p className="stat-footer">Available assigned classes</p>
                  </div>

                  <div className="stat-card">
                    <div className="stat-top">
                      <span>My Subjects</span>
                      <div className="stat-icon purple">▥</div>
                    </div>
                    <h2>{subjects.length.toLocaleString()}</h2>
                    <p className="stat-footer">Assigned subjects</p>
                  </div>

                  <div className="stat-card">
                    <div className="stat-top">
                      <span>My Grades</span>
                      <div className="stat-icon blue">▤</div>
                    </div>
                    <h2>{grades.length.toLocaleString()}</h2>
                    <p className="stat-footer">Available grade records</p>
                  </div>

                  <div className="stat-card">
                    <div className="stat-top">
                      <span>Attendance</span>
                      <div className="stat-icon green">◷</div>
                    </div>
                    <h2>
                      {attendanceRate !== null ? `${attendanceRate}%` : "—"}
                    </h2>
                    <p className="stat-footer">Today's attendance</p>
                  </div>
                </section>
              )}

              {(isAdmin || isTeacher) && (
                <section className="dashboard-grid">
                  <div className="panel overview-panel">
                    <div className="panel-header">
                      <div>
                        <h3>Academic Overview</h3>
                        <p>
                          {isAdmin
                            ? "School performance overview"
                            : "Performance in your assigned subjects"}
                        </p>
                      </div>

                      <span className="panel-tag">2026–2027</span>
                    </div>

                    <div className="overview-placeholder">
                      <div className="overview-bars">
                        {subjects.length === 0 ? (
                          <p>No subjects available.</p>
                        ) : (
                          subjects.map((subject) => {
                            const subjectGrades = grades.filter(
                              (grade) =>
                                Number(grade.subject_id) === Number(subject.id)
                            );

                            const average =
                              subjectGrades.length > 0
                                ? subjectGrades.reduce(
                                    (sum, grade) => sum + Number(grade.score),
                                    0
                                  ) / subjectGrades.length
                                : 0;

                            return (
                              <div
                                key={subject.id}
                                style={{
                                  display: "flex",
                                  flexDirection: "column",
                                  justifyContent: "flex-end",
                                  alignItems: "center",
                                  height: "220px",
                                  minWidth: "50px",
                                }}
                              >
                                <div
                                  style={{
                                    height: `${Math.max(
                                      (average / 20) * 100,
                                      5
                                    )}%`,
                                    width: "35px",
                                    background:
                                      "linear-gradient(180deg, #ffb36b, #e4772e)",
                                    borderRadius: "8px 8px 0 0",
                                  }}
                                  title={`${subject.name}: ${
                                    subjectGrades.length
                                      ? average.toFixed(2)
                                      : "No grades"
                                  }/20`}
                                ></div>

                                <span
                                  style={{
                                    fontSize: "11px",
                                    marginTop: "8px",
                                  }}
                                >
                                  {subject.name}
                                </span>

                                <span
                                  style={{
                                    fontSize: "12px",
                                    fontWeight: "bold",
                                  }}
                                >
                                  {subjectGrades.length
                                    ? average.toFixed(2)
                                    : "—"}
                                </span>
                              </div>
                            );
                          })
                        )}
                      </div>
                    </div>
                  </div>

                  {/* TODAY'S SCHEDULE */}
                  <div className="panel activity-panel">
                    <div className="panel-header">
                      <div>
                        <h3>Today's Schedule</h3>
                        <p>
                          {new Date().toLocaleDateString("en-US", {
                            weekday: "long",
                            month: "short",
                            day: "numeric",
                          })}
                        </p>
                      </div>

                      <span className="panel-tag">
                        {todaySchedules.length} Lessons
                      </span>
                    </div>

                    <div className="activity-list">
                      {loadingSchedules ? (
                        <p>Loading schedule...</p>
                      ) : todaySchedules.length === 0 ? (
                        <p style={{ padding: "20px", color: "#888" }}>
                          No classes scheduled for today.
                        </p>
                      ) : (
                        todaySchedules.map((schedule) => {
                          const schoolClass = classes.find(
                            (item) =>
                              Number(item.id) === Number(schedule.class_id)
                          );

                          const subject = subjects.find(
                            (item) =>
                              Number(item.id) === Number(schedule.subject_id)
                          );

                          const teacher = teachers.find(
                            (item) =>
                              Number(item.id) === Number(schedule.teacher_id)
                          );

                          return (
                            <div
                              key={schedule.id}
                              className="activity-item"
                              style={{
                                display: "flex",
                                alignItems: "center",
                                gap: "12px",
                              }}
                            >
                              <div className="activity-icon orange">◷</div>

                              <div
                                style={{
                                  display: "flex",
                                  flexDirection: "column",
                                  gap: "4px",
                                  flex: 1,
                                  minWidth: 0,
                                }}
                              >
                                <strong>
                                  {subject?.name || "Unknown Subject"}
                                </strong>

                                <span
                                  style={{ fontSize: "12px", color: "#888" }}
                                >
                                  {schoolClass?.name ||
                                    `Class ${schedule.class_id}`}
                                </span>

                                <span
                                  style={{ fontSize: "12px", color: "#888" }}
                                >
                                  {teacher
                                    ? `${teacher.first_name} ${teacher.last_name}`
                                    : "No teacher assigned"}
                                </span>
                              </div>

                              <div
                                style={{
                                  background: "#fff2e7",
                                  color: "#e4772e",
                                  padding: "7px 10px",
                                  borderRadius: "8px",
                                  fontSize: "11px",
                                  fontWeight: "700",
                                  whiteSpace: "nowrap",
                                }}
                              >
                                {schedule.start_time} – {schedule.end_time}
                              </div>
                            </div>
                          );
                        })
                      )}
                    </div>
                  </div>
                </section>
              )}

              {(isStudent || isParent) && (
                <section className="panel activity-panel">
                  <div className="panel-header">
                    <div>
                      <h3>Today's Schedule</h3>
                      <p>
                        {new Date().toLocaleDateString("en-US", {
                          weekday: "long",
                          month: "short",
                          day: "numeric",
                        })}
                      </p>
                    </div>

                    <span className="panel-tag">
                      {todaySchedules.length} Lessons
                    </span>
                  </div>

                  <div className="activity-list">
                    {loadingSchedules ? (
                      <p>Loading schedule...</p>
                    ) : todaySchedules.length === 0 ? (
                      <p style={{ padding: "20px", color: "#888" }}>
                        No classes scheduled for today.
                      </p>
                    ) : (
                      todaySchedules.map((schedule) => {
                        const subject = subjects.find(
                          (item) =>
                            Number(item.id) === Number(schedule.subject_id)
                        );

                        const schoolClass = classes.find(
                          (item) =>
                            Number(item.id) === Number(schedule.class_id)
                        );

                        return (
                          <div
                            key={schedule.id}
                            className="activity-item"
                            style={{
                              display: "flex",
                              alignItems: "center",
                              gap: "12px",
                            }}
                          >
                            <div className="activity-icon orange">◷</div>

                            <div style={{ flex: 1, minWidth: 0 }}>
                              <strong>
                                {subject?.name || "Unknown Subject"}
                              </strong>

                              <p style={{ fontSize: "12px", color: "#888" }}>
                                {schoolClass?.name ||
                                  `Class ${schedule.class_id}`}
                              </p>
                            </div>

                            <div
                              style={{
                                background: "#fff2e7",
                                color: "#e4772e",
                                padding: "7px 10px",
                                borderRadius: "8px",
                                fontSize: "11px",
                                fontWeight: "700",
                                whiteSpace: "nowrap",
                              }}
                            >
                              {schedule.start_time} – {schedule.end_time}
                            </div>
                          </div>
                        );
                      })
                    )}
                  </div>
                </section>
              )}

              {/* QUICK ACTIONS */}
              <section className="dashboard-quick-actions">
                <div className="quick-actions-heading">
                  <div>
                    <h3>Quick Actions</h3>
                    <p>Access your main modules instantly</p>
                  </div>
                </div>

                <div className="quick-actions-grid">
                  {isAdmin && (
                    <>
                      <button
                        onClick={() => setActiveMenu("Students")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon student-quick">
                          ♙
                        </span>
                        <span>
                          <strong>Students</strong>
                          <small>Manage students</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>

                      <button
                        onClick={() => setActiveMenu("Teachers")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon teacher-quick">
                          ♧
                        </span>
                        <span>
                          <strong>Teachers</strong>
                          <small>Manage teachers</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>

                      <button
                        onClick={() => setActiveMenu("Attendance")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon attendance-quick">
                          ◷
                        </span>
                        <span>
                          <strong>Attendance</strong>
                          <small>Track attendance</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>

                      <button
                        onClick={() => setActiveMenu("Grades")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon grades-quick">
                          ▥
                        </span>
                        <span>
                          <strong>Grades</strong>
                          <small>Student performance</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>
                    </>
                  )}

                  {isTeacher && (
                    <>
                      <button
                        onClick={() => setActiveMenu("Attendance")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon attendance-quick">
                          ◷
                        </span>
                        <span>
                          <strong>Attendance</strong>
                          <small>Record class attendance</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>

                      <button
                        onClick={() => setActiveMenu("Grades")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon grades-quick">
                          ▥
                        </span>
                        <span>
                          <strong>Grades</strong>
                          <small>Manage student grades</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>

                      <button
                        onClick={() => setActiveMenu("Homeworks")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon student-quick">
                          ▤
                        </span>
                        <span>
                          <strong>Homeworks</strong>
                          <small>Publish assignments</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>

                      <button
                        onClick={() => setActiveMenu("Assessments")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon teacher-quick">
                          ✎
                        </span>
                        <span>
                          <strong>Assessments</strong>
                          <small>Manage assessments</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>
                    </>
                  )}

                  {(isStudent || isParent) && (
                    <>
                      <button
                        onClick={() => setActiveMenu("Grades")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon grades-quick">
                          ▥
                        </span>
                        <span>
                          <strong>Grades</strong>
                          <small>
                            {isStudent
                              ? "View your grades"
                              : "View children's grades"}
                          </small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>

                      <button
                        onClick={() => setActiveMenu("Homeworks")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon student-quick">
                          ▤
                        </span>
                        <span>
                          <strong>Homeworks</strong>
                          <small>View assignments and deadlines</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>

                      <button
                        onClick={() => setActiveMenu("Calendar")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon attendance-quick">
                          📅
                        </span>
                        <span>
                          <strong>Calendar</strong>
                          <small>View academic calendar</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>

                      <button
                        onClick={() => setActiveMenu("Schedules")}
                        className="quick-action-card"
                      >
                        <span className="quick-action-icon teacher-quick">
                          ◷
                        </span>
                        <span>
                          <strong>Schedules</strong>
                          <small>View school timetable</small>
                        </span>
                        <span className="quick-action-arrow">→</span>
                      </button>
                    </>
                  )}
                </div>
              </section>

              {/* ATTENDANCE OVERVIEW */}
              {(isAdmin || isTeacher) && (
                <section className="attendance-overview-panel">
                  <div className="attendance-overview-header">
                    <div>
                      <h3>Attendance Overview</h3>
                      <p>
                        {isAdmin
                          ? "Today's school attendance statistics"
                          : "Today's attendance in your assigned classes"}
                      </p>
                    </div>

                    <span className="attendance-date-label">{today}</span>
                  </div>

                  <div className="attendance-overview-content">
                    <div className="attendance-chart-area">
                      <div
                        className="attendance-donut"
                        style={{
                          background: `conic-gradient(
                            #36a875 0% ${presentPercentage}%,
                            #f06c6c ${presentPercentage}% ${
                            presentPercentage + absentPercentage
                          }%,
                            #f2a65a ${presentPercentage + absentPercentage}% ${
                            presentPercentage +
                            absentPercentage +
                            latePercentage
                          }%,
                            #e5e7eb ${
                              presentPercentage +
                              absentPercentage +
                              latePercentage
                            }% 100%
                          )`,
                        }}
                      >
                        <div className="attendance-donut-inner">
                          <strong>
                            {attendanceRate !== null
                              ? `${attendanceRate}%`
                              : "—"}
                          </strong>
                          <span>Attendance</span>
                        </div>
                      </div>
                    </div>

                    <div className="attendance-status-list">
                      <div className="attendance-status-item">
                        <span className="attendance-status-dot present-dot"></span>
                        <div>
                          <strong>Present</strong>
                          <span>{presentCount} students</span>
                        </div>
                        <b>{presentPercentage}%</b>
                      </div>

                      <div className="attendance-status-item">
                        <span className="attendance-status-dot absent-dot"></span>
                        <div>
                          <strong>Absent</strong>
                          <span>{absentCount} students</span>
                        </div>
                        <b>{absentPercentage}%</b>
                      </div>

                      <div className="attendance-status-item">
                        <span className="attendance-status-dot late-dot"></span>
                        <div>
                          <strong>Late</strong>
                          <span>{lateCount} students</span>
                        </div>
                        <b>{latePercentage}%</b>
                      </div>

                      <div className="attendance-status-item">
                        <span className="attendance-status-dot excused-dot"></span>
                        <div>
                          <strong>Excused / Other</strong>
                          <span>
                            {Math.max(
                              totalAttendanceToday -
                                presentCount -
                                absentCount -
                                lateCount,
                              0
                            )}{" "}
                            records
                          </span>
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="attendance-bottom-info">
                    <span>Today's recorded attendance</span>
                    <strong>{totalAttendanceToday} records</strong>
                  </div>
                </section>
              )}

              <footer className="dashboard-footer">
                <span>NEXORA © 2026</span>
                <span>Academic Excellence & Data Analytics</span>
              </footer>
            </>
          )}

          {/* STUDENTS MODULE */}
          {activeMenu === "Students" && (
            <>
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>
                  <h1>Students</h1>
                  <p className="welcome-description">
                    Manage and monitor student records.
                  </p>
                </div>
              </div>

              <section className="stats-grid">
                <div className="stat-card">
                  <div className="stat-top">
                    <span>Total Students</span>
                    <div className="stat-icon blue">♙</div>
                  </div>
                  <h2>{students.length}</h2>
                  <p className="stat-footer">Students in database</p>
                </div>
              </section>

              <div className="panel">
                <div className="panel-header">
                  <div>
                    <h3>Student Records</h3>
                    <p>Students retrieved from the database</p>
                  </div>

                  {canManageSchool && (
                    <button
                      type="button"
                      className="add-student-button"
                      onClick={() => {
                        if (showStudentForm) {
                          handleCancelStudentForm();
                        } else {
                          setEditingStudentId(null);
                          setStudentForm(emptyStudentForm);
                          setShowStudentForm(true);
                          setFormMessage("");
                        }
                      }}
                    >
                      {showStudentForm ? "Close Form" : "+ Add Student"}
                    </button>
                  )}
                </div>

                {canManageSchool && showStudentForm && (
                  <form
                    onSubmit={
                      editingStudentId
                        ? handleUpdateStudent
                        : handleAddStudent
                    }
                    className="student-form"
                  >
                    <h3>
                      {editingStudentId ? "Edit Student" : "New Student"}
                    </h3>

                    <div className="student-form-grid">
                      {userRole === "super_admin" && (
                        <div className="form-field">
                          <label>Establishment *</label>
                          <select
                            name="establishment_id"
                            value={studentForm.establishment_id}
                            onChange={handleStudentChange}
                            required
                          >
                            <option value="">Select establishment</option>
                            {establishments.map((est) => (
                              <option key={est.id} value={est.id}>
                                {est.name}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}

                      <div className="form-field">
                        <label>First Name *</label>
                        <input
                          name="first_name"
                          value={studentForm.first_name}
                          onChange={handleStudentChange}
                          placeholder="First name"
                          required
                        />
                      </div>

                      <div className="form-field">
                        <label>Last Name *</label>
                        <input
                          name="last_name"
                          value={studentForm.last_name}
                          onChange={handleStudentChange}
                          placeholder="Last name"
                          required
                        />
                      </div>

                      <div className="form-field">
                        <label>Birth Date</label>
                        <input
                          name="birth_date"
                          type="date" 
                          min="1900-01-01" 
                          max="9999-12-31"
                          value={studentForm.birth_date}
                          onChange={handleStudentChange}
                        />
                      </div>

                      <div className="form-field">
                        <label>Gender</label>
                        <select
                          name="gender"
                          value={studentForm.gender}
                          onChange={handleStudentChange}
                        >
                          <option value="">Select gender</option>
                          <option value="Male">Male</option>
                          <option value="Female">Female</option>
                        </select>
                      </div>

                      <div className="form-field">
                        <label>Class (optional)</label>
                        <select
                          name="class_id"
                          value={studentForm.class_id}
                          onChange={handleStudentChange}
                        >
                          <option value="">Select class</option>

                          {classes
                            .filter(
                              (c) =>
                                !studentForm.establishment_id ||
                                Number(c.establishment_id) ===
                                  Number(studentForm.establishment_id)
                            )
                            .map((schoolClass) => (
                              <option
                                key={schoolClass.id}
                                value={schoolClass.id}
                              >
                                {schoolClass.name} -{" "}
                                {schoolClass.academic_year || "No year"}
                              </option>
                            ))}
                        </select>
                      </div>
                    </div>

                    <div className="student-form-actions">
                      <button
                        type="button"
                        className="cancel-button"
                        onClick={handleCancelStudentForm}
                      >
                        Cancel
                      </button>

                      <button
                        type="submit"
                        className="add-student-button"
                        disabled={savingStudent}
                      >
                        {savingStudent
                          ? "Saving..."
                          : editingStudentId
                          ? "Save Changes"
                          : "Save Student"}
                      </button>
                    </div>
                  </form>
                )}

                {canManageSchool && formMessage && (
                  <p className="form-message">{formMessage}</p>
                )}

                <div className="student-toolbar">
                  <input
                    type="text"
                    className="student-search"
                    placeholder="Search by name or ID..."
                    value={searchStudent}
                    onChange={(e) => setSearchStudent(e.target.value)}
                  />

                  <span className="student-count">
                    {filteredStudents.length} student(s)
                  </span>
                </div>

                {loadingStudents ? (
                  <p>Loading students...</p>
                ) : studentsError ? (
                  <p className="error-message">{studentsError}</p>
                ) : filteredStudents.length === 0 ? (
                  <p className="empty-message">No students found.</p>
                ) : (
                  <div className="student-table-container">
                    <table className="student-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>First Name</th>
                          <th>Last Name</th>
                          <th>Gender</th>
                          <th>Birth Date</th>
                          <th>Class</th>
                          {userRole === "super_admin" && <th>Establishment</th>}
                          {canManageSchool && <th>Actions</th>}
                        </tr>
                      </thead>

                      <tbody>
                        {filteredStudents.map((student) => (
                          <tr key={student.id}>
                            <td>{student.id}</td>
                            <td>{student.first_name}</td>
                            <td>{student.last_name}</td>
                            <td>{student.gender || "-"}</td>
                            <td>{student.birth_date || "-"}</td>

                            <td>
                              {classes.find(
                                (schoolClass) =>
                                  Number(schoolClass.id) ===
                                  Number(student.class_id)
                              )?.name || "-"}
                            </td>

                            {userRole === "super_admin" && (
                              <td>
                                {getEstablishmentName(student.establishment_id)}
                              </td>
                            )}

                            {canManageSchool && (
                              <td>
                                <div className="student-actions">
                                  <button
                                    type="button"
                                    className="edit-student-button"
                                    onClick={() => handleEditStudent(student)}
                                  >
                                    Edit
                                  </button>

                                  <button
                                    type="button"
                                    className="delete-student-button"
                                    disabled={
                                      deletingStudentId === student.id
                                    }
                                    onClick={() =>
                                      handleDeleteStudent(student.id)
                                    }
                                  >
                                    {deletingStudentId === student.id
                                      ? "Deleting..."
                                      : "Delete"}
                                  </button>
                                </div>
                              </td>
                            )}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}

          {/* TEACHERS MODULE */}
          {activeMenu === "Teachers" && (
            <>
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>
                  <h1>Teachers</h1>
                  <p className="welcome-description">
                    Manage and monitor teacher records.
                  </p>
                </div>
              </div>

              <section className="stats-grid">
                <div className="stat-card">
                  <div className="stat-top">
                    <span>Total Teachers</span>
                    <div className="stat-icon purple">♧</div>
                  </div>
                  <h2>{teachers.length}</h2>
                  <p className="stat-footer">Teachers in database</p>
                </div>
              </section>

              <div className="panel">
                <div className="panel-header">
                  <div>
                    <h3>Teacher Records</h3>
                    <p>Teachers retrieved from the database</p>
                  </div>

                  {canManageSchool && (
                    <button
                      className="add-student-button"
                      onClick={() => {
                        if (showTeacherForm) {
                          handleCancelTeacherForm();
                        } else {
                          setEditingTeacherId(null);
                          setTeacherForm(emptyTeacherForm);
                          setShowTeacherForm(true);
                          setTeacherFormMessage("");
                        }
                      }}
                    >
                      {showTeacherForm ? "Close Form" : "+ Add Teacher"}
                    </button>
                  )}
                </div>

                {canManageSchool && showTeacherForm && (
                  <form
                    onSubmit={
                      editingTeacherId
                        ? handleUpdateTeacher
                        : handleAddTeacher
                    }
                    className="student-form"
                  >
                    <h3>
                      {editingTeacherId ? "Edit Teacher" : "New Teacher"}
                    </h3>

                    <div className="student-form-grid">
                      {userRole === "super_admin" && (
                        <div className="form-field">
                          <label>Establishment *</label>
                          <select
                            name="establishment_id"
                            value={teacherForm.establishment_id}
                            onChange={handleTeacherChange}
                            required
                          >
                            <option value="">Select establishment</option>
                            {establishments.map((est) => (
                              <option key={est.id} value={est.id}>
                                {est.name}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}

                      <div className="form-field">
                        <label>First Name *</label>
                        <input
                          name="first_name"
                          value={teacherForm.first_name}
                          onChange={handleTeacherChange}
                          placeholder="First name"
                          required
                        />
                      </div>

                      <div className="form-field">
                        <label>Last Name *</label>
                        <input
                          name="last_name"
                          value={teacherForm.last_name}
                          onChange={handleTeacherChange}
                          placeholder="Last name"
                          required
                        />
                      </div>

                      <div className="form-field">
                        <label>Email</label>
                        <input
                          name="email"
                          type="email"
                          value={teacherForm.email}
                          onChange={handleTeacherChange}
                          placeholder="teacher@email.com"
                        />
                      </div>
                    </div>

                    <div className="student-form-actions">
                      <button
                        type="button"
                        className="cancel-button"
                        onClick={handleCancelTeacherForm}
                      >
                        Cancel
                      </button>

                      <button
                        type="submit"
                        className="add-student-button"
                        disabled={savingTeacher}
                      >
                        {savingTeacher
                          ? "Saving..."
                          : editingTeacherId
                          ? "Save Changes"
                          : "Save Teacher"}
                      </button>
                    </div>
                  </form>
                )}

                {canManageSchool && teacherFormMessage && (
                  <p className="form-message">{teacherFormMessage}</p>
                )}

                <div className="student-toolbar">
                  <input
                    type="text"
                    className="student-search"
                    placeholder="Search by name, email or ID..."
                    value={searchTeacher}
                    onChange={(e) => setSearchTeacher(e.target.value)}
                  />

                  <span className="student-count">
                    {filteredTeachers.length} teacher(s)
                  </span>
                </div>

                {loadingTeachers ? (
                  <p>Loading teachers...</p>
                ) : teachersError ? (
                  <p className="error-message">{teachersError}</p>
                ) : filteredTeachers.length === 0 ? (
                  <p className="empty-message">No teachers found.</p>
                ) : (
                  <div className="student-table-container">
                    <table className="student-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>First Name</th>
                          <th>Last Name</th>
                          <th>Email</th>
                          <th>Establishment</th>

                          {canManageSchool && <th>Actions</th>}
                        </tr>
                      </thead>

                      <tbody>
                        {filteredTeachers.map((teacher) => (
                          <tr key={teacher.id}>
                            <td>{teacher.id}</td>
                            <td>{teacher.first_name}</td>
                            <td>{teacher.last_name}</td>
                            <td>{teacher.email || "-"}</td>
                            <td>
                              {getEstablishmentName(teacher.establishment_id)}
                            </td>

                            {canManageSchool && (
                              <td>
                                <div className="student-actions">
                                  <button
                                    className="edit-student-button"
                                    onClick={() => handleEditTeacher(teacher)}
                                  >
                                    Edit
                                  </button>

                                  <button
                                    className="delete-student-button"
                                    disabled={
                                      deletingTeacherId === teacher.id
                                    }
                                    onClick={() =>
                                      handleDeleteTeacher(teacher.id)
                                    }
                                  >
                                    {deletingTeacherId === teacher.id
                                      ? "Deleting..."
                                      : "Delete"}
                                  </button>
                                </div>
                              </td>
                            )}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}

          {/* CLASSES MODULE */}
          {activeMenu === "Classes" && (
            <>
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>
                  <h1>Classes</h1>
                  <p className="welcome-description">
                    Manage and monitor school classes.
                  </p>
                </div>
              </div>

              <section className="stats-grid">
                <div className="stat-card">
                  <div className="stat-top">
                    <span>Total Classes</span>
                    <div className="stat-icon orange">▤</div>
                  </div>
                  <h2>{classes.length}</h2>
                  <p className="stat-footer">Classes in database</p>
                </div>
              </section>

              <div className="panel">
                <div className="panel-header">
                  <div>
                    <h3>Class Records</h3>
                    <p>Classes retrieved from the database</p>
                  </div>

                  {canManageSchool && (
                    <button
                      className="add-student-button"
                      onClick={() => {
                        if (showClassForm) {
                          handleCancelClassForm();
                        } else {
                          setEditingClassId(null);
                          setClassForm(emptyClassForm);
                          setShowClassForm(true);
                          setClassFormMessage("");
                        }
                      }}
                    >
                      {showClassForm ? "Close Form" : "+ Add Class"}
                    </button>
                  )}
                </div>

                {canManageSchool && showClassForm && (
                  <form
                    onSubmit={
                      editingClassId ? handleUpdateClass : handleAddClass
                    }
                    className="student-form"
                  >
                    <h3>{editingClassId ? "Edit Class" : "New Class"}</h3>

                    <div className="student-form-grid">
                      {userRole === "super_admin" && (
                        <div className="form-field">
                          <label>Establishment *</label>
                          <select
                            name="establishment_id"
                            value={classForm.establishment_id}
                            onChange={handleClassChange}
                            required
                          >
                            <option value="">Select establishment</option>
                            {establishments.map((est) => (
                              <option key={est.id} value={est.id}>
                                {est.name}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}

                      <div className="form-field">
                        <label>Class Name *</label>
                        <input
                          name="name"
                          value={classForm.name}
                          onChange={handleClassChange}
                          placeholder="e.g. 3eme Informatique"
                          required
                        />
                      </div>

                      <div className="form-field">
                        <label>Academic Year</label>
                        <input
                          name="academic_year"
                          value={classForm.academic_year}
                          onChange={handleClassChange}
                          placeholder="2026-2027"
                        />
                      </div>
                    </div>

                    <div className="student-form-actions">
                      <button
                        type="button"
                        className="cancel-button"
                        onClick={handleCancelClassForm}
                      >
                        Cancel
                      </button>

                      <button
                        type="submit"
                        className="add-student-button"
                        disabled={savingClass}
                      >
                        {savingClass
                          ? "Saving..."
                          : editingClassId
                          ? "Save Changes"
                          : "Save Class"}
                      </button>
                    </div>
                  </form>
                )}

                {canManageSchool && classFormMessage && (
                  <p className="form-message">{classFormMessage}</p>
                )}

                <div className="student-toolbar">
                  <input
                    type="text"
                    className="student-search"
                    placeholder="Search by class name, year or school..."
                    value={searchClass}
                    onChange={(e) => setSearchClass(e.target.value)}
                  />

                  <span className="student-count">
                    {filteredClasses.length} class(es)
                  </span>
                </div>

                {loadingClasses ? (
                  <p>Loading classes...</p>
                ) : classesError ? (
                  <p className="error-message">{classesError}</p>
                ) : filteredClasses.length === 0 ? (
                  <p className="empty-message">No classes found.</p>
                ) : (
                  <div className="student-table-container">
                    <table className="student-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Class Name</th>
                          <th>Establishment</th>
                          <th>Academic Year</th>

                          {canManageSchool && <th>Actions</th>}
                        </tr>
                      </thead>

                      <tbody>
                        {filteredClasses.map((schoolClass) => (
                          <tr key={schoolClass.id}>
                            <td>{schoolClass.id}</td>
                            <td>{schoolClass.name}</td>
                            <td>
                              {getEstablishmentName(
                                schoolClass.establishment_id
                              )}
                            </td>
                            <td>{schoolClass.academic_year || "-"}</td>

                            {canManageSchool && (
                              <td>
                                <div className="student-actions">
                                  <button
                                    className="edit-student-button"
                                    onClick={() => handleEditClass(schoolClass)}
                                  >
                                    Edit
                                  </button>

                                  <button
                                    className="delete-student-button"
                                    disabled={
                                      deletingClassId === schoolClass.id
                                    }
                                    onClick={() =>
                                      handleDeleteClass(schoolClass.id)
                                    }
                                  >
                                    {deletingClassId === schoolClass.id
                                      ? "Deleting..."
                                      : "Delete"}
                                  </button>
                                </div>
                              </td>
                            )}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}

          {/* SUBJECTS MODULE */}
          {activeMenu === "Subjects" && (
            <>
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>
                  <h1>Subjects</h1>
                  <p className="welcome-description">
                    Manage and monitor school subjects.
                  </p>
                </div>
              </div>

              <section className="stats-grid">
                <div className="stat-card">
                  <div className="stat-top">
                    <span>Total Subjects</span>
                    <div className="stat-icon purple">▣</div>
                  </div>
                  <h2>{subjects.length}</h2>
                  <p className="stat-footer">Subjects in database</p>
                </div>
              </section>

              <div className="panel">
                <div className="panel-header">
                  <div>
                    <h3>Subject Records</h3>
                    <p>Subjects retrieved from the database</p>
                  </div>

                  {canManageSchool && (
                    <button
                      className="add-student-button"
                      onClick={() => {
                        if (showSubjectForm) {
                          handleCancelSubjectForm();
                        } else {
                          setEditingSubjectId(null);
                          setSubjectForm(emptySubjectForm);
                          setShowSubjectForm(true);
                          setSubjectFormMessage("");
                        }
                      }}
                    >
                      {showSubjectForm ? "Close Form" : "+ Add Subject"}
                    </button>
                  )}
                </div>

                {canManageSchool && showSubjectForm && (
                  <form
                    onSubmit={
                      editingSubjectId
                        ? handleUpdateSubject
                        : handleAddSubject
                    }
                    className="student-form"
                  >
                    <h3>
                      {editingSubjectId ? "Edit Subject" : "New Subject"}
                    </h3>

                    <div className="student-form-grid">
                      {userRole === "super_admin" && (
                        <div className="form-field">
                          <label>Establishment *</label>
                          <select
                            name="establishment_id"
                            value={subjectForm.establishment_id}
                            onChange={handleSubjectChange}
                            required
                          >
                            <option value="">Select establishment</option>
                            {establishments.map((est) => (
                              <option key={est.id} value={est.id}>
                                {est.name}
                              </option>
                            ))}
                          </select>
                        </div>
                      )}

                      <div className="form-field">
                        <label>Subject Name *</label>
                        <input
                          name="name"
                          value={subjectForm.name}
                          onChange={handleSubjectChange}
                          placeholder="e.g. Mathematics"
                          required
                        />
                      </div>
                    </div>

                    <div className="student-form-actions">
                      <button
                        type="button"
                        className="cancel-button"
                        onClick={handleCancelSubjectForm}
                      >
                        Cancel
                      </button>

                      <button
                        type="submit"
                        className="add-student-button"
                        disabled={savingSubject}
                      >
                        {savingSubject
                          ? "Saving..."
                          : editingSubjectId
                          ? "Save Changes"
                          : "Save Subject"}
                      </button>
                    </div>
                  </form>
                )}

                {canManageSchool && subjectFormMessage && (
                  <p className="form-message">{subjectFormMessage}</p>
                )}

                <div className="student-toolbar">
                  <input
                    type="text"
                    className="student-search"
                    placeholder="Search by subject name, ID or establishment..."
                    value={searchSubject}
                    onChange={(e) => setSearchSubject(e.target.value)}
                  />

                  <span className="student-count">
                    {filteredSubjects.length} subject(s)
                  </span>
                </div>

                {loadingSubjects ? (
                  <p>Loading subjects...</p>
                ) : subjectsError ? (
                  <p className="error-message">{subjectsError}</p>
                ) : filteredSubjects.length === 0 ? (
                  <p className="empty-message">No subjects found.</p>
                ) : (
                  <div className="student-table-container">
                    <table className="student-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Subject Name</th>
                          <th>Establishment</th>

                          {canManageSchool && <th>Actions</th>}
                        </tr>
                      </thead>

                      <tbody>
                        {filteredSubjects.map((subject) => (
                          <tr key={subject.id}>
                            <td>{subject.id}</td>
                            <td>{subject.name}</td>
                            <td>
                              {getEstablishmentName(subject.establishment_id)}
                            </td>

                            {canManageSchool && (
                              <td>
                                <div className="student-actions">
                                  <button
                                    className="edit-student-button"
                                    onClick={() => handleEditSubject(subject)}
                                  >
                                    Edit
                                  </button>

                                  <button
                                    className="delete-student-button"
                                    disabled={
                                      deletingSubjectId === subject.id
                                    }
                                    onClick={() =>
                                      handleDeleteSubject(subject.id)
                                    }
                                  >
                                    {deletingSubjectId === subject.id
                                      ? "Deleting..."
                                      : "Delete"}
                                  </button>
                                </div>
                              </td>
                            )}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}

          {/* GRADES MODULE */}
          {activeMenu === "Grades" && (
            <>
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>
                  <h1>Grades</h1>
                  <p className="welcome-description">
                    Manage and monitor student grades.
                  </p>
                </div>
              </div>

              <section className="stats-grid">
                <div className="stat-card">
                  <div className="stat-top">
                    <span>Total Grades</span>
                    <div className="stat-icon purple">▥</div>
                  </div>
                  <h2>{grades.length}</h2>
                  <p className="stat-footer">Grades in database</p>
                </div>
              </section>

              <div className="panel">
                <div className="panel-header">
                  <div>
                    <h3>Grade Records</h3>
                    <p>Grades retrieved from the database</p>
                  </div>

                  {canManageAcademic && (
                    <button
                      className="add-student-button"
                      onClick={() => {
                        if (showGradeForm) {
                          handleCancelGradeForm();
                        } else {
                          setEditingGradeId(null);
                          setGradeForm(emptyGradeForm);
                          setShowGradeForm(true);
                          setGradeFormMessage("");
                        }
                      }}
                    >
                      {showGradeForm ? "Close Form" : "+ Add Grade"}
                    </button>
                  )}
                </div>

                {canManageAcademic && showGradeForm && (
                  <form
                    onSubmit={
                      editingGradeId ? handleUpdateGrade : handleAddGrade
                    }
                    className="student-form"
                  >
                    <h3>{editingGradeId ? "Edit Grade" : "New Grade"}</h3>

                    <div className="student-form-grid">
                      <div className="form-field">
                        <label>Student *</label>
                        <select
                          name="student_id"
                          value={gradeForm.student_id}
                          onChange={(e) =>
                            setGradeForm({
                              ...gradeForm,
                              student_id: e.target.value,
                              subject_id: "",
                              teacher_id: "",
                            })
                          }
                          required
                        >
                          <option value="">Select student</option>
                          {students.map((student) => (
                            <option key={student.id} value={student.id}>
                              {formatStudentName(student)}
                              {userRole === "super_admin"
                                ? ` (${getEstablishmentName(
                                    student.establishment_id
                                  )})`
                                : ""}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="form-field">
                        <label>Subject *</label>
                        <select
                          name="subject_id"
                          value={gradeForm.subject_id}
                          onChange={handleGradeChange}
                          required
                        >
                          <option value="">Select subject</option>
                          {subjects
                            .filter(
                              (sub) =>
                                !gradeTargetEstablishmentId ||
                                Number(sub.establishment_id) ===
                                  Number(gradeTargetEstablishmentId)
                            )
                            .map((subject) => (
                              <option key={subject.id} value={subject.id}>
                                {subject.name}
                              </option>
                            ))}
                        </select>
                      </div>

                      <div className="form-field">
                        <label>Teacher (optional)</label>
                        <select
                          name="teacher_id"
                          value={gradeForm.teacher_id}
                          onChange={handleGradeChange}
                        >
                          <option value="">Select teacher</option>
                          {teachers
                            .filter(
                              (t) =>
                                !gradeTargetEstablishmentId ||
                                Number(t.establishment_id) ===
                                  Number(gradeTargetEstablishmentId)
                            )
                            .map((teacher) => (
                              <option key={teacher.id} value={teacher.id}>
                                {teacher.first_name} {teacher.last_name}
                              </option>
                            ))}
                        </select>
                      </div>

                      <div className="form-field">
                        <label>Score *</label>
                        <input
                          name="score"
                          type="number"
                          min="0"
                          max="20"
                          step="0.25"
                          value={gradeForm.score}
                          onChange={handleGradeChange}
                          placeholder="Enter score (0 - 20)"
                          required
                        />
                      </div>

                      <div className="form-field">
                        <label>Exam Date</label>
                        <input
                          name="exam_date"
                          type="date"
                           min="2026-01-01"
                           max="2027-12-31" 
                          value={gradeForm.exam_date}
                          onChange={handleGradeChange}
                        />
                      </div>
                    </div>

                    <div className="student-form-actions">
                      <button
                        type="button"
                        className="cancel-button"
                        onClick={handleCancelGradeForm}
                      >
                        Cancel
                      </button>

                      <button
                        type="submit"
                        className="add-student-button"
                        disabled={savingGrade}
                      >
                        {savingGrade
                          ? "Saving..."
                          : editingGradeId
                          ? "Save Changes"
                          : "Save Grade"}
                      </button>
                    </div>
                  </form>
                )}

                {canManageAcademic && gradeFormMessage && (
                  <p className="form-message">{gradeFormMessage}</p>
                )}

                <div className="student-toolbar">
                  <input
                    type="text"
                    className="student-search"
                    placeholder="Search by student, subject or score..."
                    value={searchGrade}
                    onChange={(e) => setSearchGrade(e.target.value)}
                  />

                  <span className="student-count">
                    {filteredGrades.length} grade(s)
                  </span>
                </div>

                {loadingGrades ? (
                  <p>Loading grades...</p>
                ) : gradesError ? (
                  <p className="error-message">{gradesError}</p>
                ) : filteredGrades.length === 0 ? (
                  <p className="empty-message">No grades found.</p>
                ) : (
                  <div className="student-table-container">
                    <table className="student-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Student</th>
                          <th>Subject</th>
                          <th>Teacher</th>
                          <th>Score</th>
                          <th>Exam Date</th>
                          {canManageAcademic && <th>Actions</th>}
                        </tr>
                      </thead>

                      <tbody>
                        {filteredGrades.map((grade) => {
                          const student = students.find(
                            (s) => Number(s.id) === Number(grade.student_id)
                          );

                          const subject = subjects.find(
                            (s) => Number(s.id) === Number(grade.subject_id)
                          );

                          const teacher = teachers.find(
                            (t) => Number(t.id) === Number(grade.teacher_id)
                          );

                          return (
                            <tr key={grade.id}>
                              <td>{grade.id}</td>

                              <td>
                                {student
                                  ? formatStudentName(student)
                                  : `Student #${grade.student_id}`}
                              </td>

                              <td>
                                {subject
                                  ? subject.name
                                  : `Subject #${grade.subject_id}`}
                              </td>

                              <td>
                                {teacher
                                  ? `${teacher.first_name} ${teacher.last_name}`
                                  : "-"}
                              </td>

                              <td>{grade.score}</td>
                              <td>{grade.exam_date || "-"}</td>

                              {canManageAcademic && (
                                <td>
                                  <div className="student-actions">
                                    <button
                                      className="edit-student-button"
                                      onClick={() => handleEditGrade(grade)}
                                    >
                                      Edit
                                    </button>

                                    <button
                                      className="delete-student-button"
                                      disabled={deletingGradeId === grade.id}
                                      onClick={() =>
                                        handleDeleteGrade(grade.id)
                                      }
                                    >
                                      {deletingGradeId === grade.id
                                        ? "Deleting..."
                                        : "Delete"}
                                    </button>
                                  </div>
                                </td>
                              )}
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </>
          )}

          {/* ATTENDANCE MODULE */}
          {activeMenu === "Attendance" && (
            <div className="module-container">
              <div className="module-header">
                <div>
                  <h2>Attendance</h2>
                  <p>Manage student attendance records</p>
                </div>

                {canManageAcademic && (
                  <button onClick={handleAddAttendance}>+ Add Attendance</button>
                )}
              </div>

              <div className="stats-container">
                <div className="stat-card">
                  <h3>Total</h3>
                  <p>{attendance.length}</p>
                </div>

                <div className="stat-card">
                  <h3>Present</h3>
                  <p>
                    {attendance.filter((a) => a.status === "Present").length}
                  </p>
                </div>

                <div className="stat-card">
                  <h3>Absent</h3>
                  <p>
                    {attendance.filter((a) => a.status === "Absent").length}
                  </p>
                </div>

                <div className="stat-card">
                  <h3>Late</h3>
                  <p>{attendance.filter((a) => a.status === "Late").length}</p>
                </div>

                <div className="stat-card">
                  <h3>Excused</h3>
                  <p>
                    {attendance.filter((a) => a.status === "Excused").length}
                  </p>
                </div>
              </div>

              <input
                type="text"
                placeholder="Search by student, status or date..."
                value={searchAttendance}
                onChange={(e) => setSearchAttendance(e.target.value)}
              />

              {canManageAcademic && showAttendanceForm && (
                <form
                  onSubmit={handleUpdateAttendance}
                  className="form-container"
                >
                  <h3>
                    {editingAttendanceId
                      ? "Edit Attendance"
                      : "Add Attendance"}
                  </h3>

                  <label>Student</label>
                  <select
                    name="student_id"
                    value={attendanceForm.student_id}
                    onChange={handleAttendanceChange}
                    required
                  >
                    <option value="">Select Student</option>

                    {students.map((student) => (
                      <option key={student.id} value={student.id}>
                        {formatStudentName(student)}
                        {userRole === "super_admin"
                          ? ` (${getEstablishmentName(
                              student.establishment_id
                            )})`
                          : ""}
                      </option>
                    ))}
                  </select>

                  <label>Date</label>
                  <input
                    type="date" 
                    min="2026-01-01" 
                    max="2027-12-31"
                    name="attendance_date"
                    value={attendanceForm.attendance_date}
                    onChange={handleAttendanceChange}
                    required
                  />

                  <label>Status</label>
                  <select
                    name="status"
                    value={attendanceForm.status}
                    onChange={handleAttendanceChange}
                    required
                  >
                    <option value="Present">Present</option>
                    <option value="Absent">Absent</option>
                    <option value="Late">Late</option>
                    <option value="Excused">Excused</option>
                  </select>

                  <label>Justification</label>
                  <textarea
                    name="justification"
                    value={attendanceForm.justification}
                    onChange={handleAttendanceChange}
                    placeholder="Optional justification..."
                  />

                  <div className="form-buttons">
                    <button type="submit" disabled={savingAttendance}>
                      {savingAttendance
                        ? "Saving..."
                        : editingAttendanceId
                        ? "Update"
                        : "Save"}
                    </button>

                    <button type="button" onClick={handleCancelAttendanceForm}>
                      Cancel
                    </button>
                  </div>

                  {attendanceFormMessage && <p>{attendanceFormMessage}</p>}
                </form>
              )}

              {loadingAttendance ? (
                <p>Loading attendance...</p>
              ) : attendanceError ? (
                <p className="error-message">{attendanceError}</p>
              ) : (
                <table>
                  <thead>
                    <tr>
                      <th>Student</th>
                      <th>Date</th>
                      <th>Status</th>
                      <th>Justification</th>
                      {canManageAcademic && <th>Actions</th>}
                    </tr>
                  </thead>

                  <tbody>
                    {filteredAttendance.length === 0 ? (
                      <tr>
                        <td colSpan={canManageAcademic ? 5 : 4}>
                          No attendance records found.
                        </td>
                      </tr>
                    ) : (
                      filteredAttendance.map((item) => {
                        const student = students.find(
                          (s) => Number(s.id) === Number(item.student_id)
                        );

                        return (
                          <tr key={item.id}>
                            <td>
                              {student
                                ? formatStudentName(student)
                                : `Student #${item.student_id}`}
                            </td>

                            <td>{item.attendance_date}</td>
                            <td>{item.status}</td>
                            <td>{item.justification || "-"}</td>

                            {canManageAcademic && (
                              <td>
                                <button
                                  onClick={() => handleEditAttendance(item)}
                                >
                                  Edit
                                </button>

                                <button
                                  onClick={() =>
                                    handleDeleteAttendance(item.id)
                                  }
                                  disabled={deletingAttendanceId === item.id}
                                >
                                  {deletingAttendanceId === item.id
                                    ? "Deleting..."
                                    : "Delete"}
                                </button>
                              </td>
                            )}
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {/* =========================
              SCHEDULES MODULE
          ========================= */}
          {activeMenu === "Schedules" && (
            <div className="schedules-page">
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>
                  <h1>Schedules</h1>
                  <p className="welcome-description">
                    Organize lessons, teachers and classes throughout the week.
                  </p>
                </div>

                {canManageSchool && (
                  <button
                    className="primary-button"
                    onClick={() => setShowScheduleForm(!showScheduleForm)}
                  >
                    + Add Lesson
                  </button>
                )}
              </div>

              {canManageSchool && showScheduleForm && (
                <div className="schedule-form-card">
                  <h3>{editingScheduleId ? "Edit Lesson" : "New Lesson"}</h3>

                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      addSchedule();
                    }}
                  >
                    <div className="schedule-form-grid">
                      <div>
                        <label>Class</label>
                        <select
                          value={newSchedule.class_id}
                          onChange={(e) =>
                            setNewSchedule({
                              ...newSchedule,
                              class_id: e.target.value,
                              subject_id: "",
                              teacher_id: "",
                            })
                          }
                          required
                        >
                          <option value="">Select class</option>

                          {classes.map((cls) => (
                            <option key={cls.id} value={cls.id}>
                              {cls.name}
                              {userRole === "super_admin"
                                ? ` (${getEstablishmentName(
                                    cls.establishment_id
                                  )})`
                                : ""}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div>
                        <label>Subject</label>
                        <select
                          value={newSchedule.subject_id}
                          onChange={(e) =>
                            setNewSchedule({
                              ...newSchedule,
                              subject_id: e.target.value,
                            })
                          }
                          required
                        >
                          <option value="">Select subject</option>

                          {subjects
                            .filter((subject) => {
                              const selectedCls = classes.find(
                                (c) =>
                                  Number(c.id) === Number(newSchedule.class_id)
                              );
                              return (
                                !selectedCls ||
                                Number(subject.establishment_id) ===
                                  Number(selectedCls.establishment_id)
                              );
                            })
                            .map((subject) => (
                              <option key={subject.id} value={subject.id}>
                                {subject.name}
                              </option>
                            ))}
                        </select>
                      </div>

                      <div>
                        <label>Teacher</label>
                        <select
                          value={newSchedule.teacher_id}
                          onChange={(e) =>
                            setNewSchedule({
                              ...newSchedule,
                              teacher_id: e.target.value,
                            })
                          }
                        >
                          <option value="">No teacher assigned</option>

                          {teachers
                            .filter((teacher) => {
                              const selectedCls = classes.find(
                                (c) =>
                                  Number(c.id) === Number(newSchedule.class_id)
                              );
                              return (
                                !selectedCls ||
                                Number(teacher.establishment_id) ===
                                  Number(selectedCls.establishment_id)
                              );
                            })
                            .map((teacher) => (
                              <option key={teacher.id} value={teacher.id}>
                                {teacher.first_name} {teacher.last_name}
                              </option>
                            ))}
                        </select>
                      </div>

                      <div>
                        <label>Day</label>
                        <select
                          value={newSchedule.day_of_week}
                          onChange={(e) =>
                            setNewSchedule({
                              ...newSchedule,
                              day_of_week: e.target.value,
                            })
                          }
                          required
                        >
                          <option value="Monday">Monday</option>
                          <option value="Tuesday">Tuesday</option>
                          <option value="Wednesday">Wednesday</option>
                          <option value="Thursday">Thursday</option>
                          <option value="Friday">Friday</option>
                          <option value="Saturday">Saturday</option>
                          <option value="Sunday">Sunday</option>
                        </select>
                      </div>

                      <div>
                        <label>Start Time</label>
                        <input
                          type="time"
                          value={newSchedule.start_time}
                          onChange={(e) =>
                            setNewSchedule({
                              ...newSchedule,
                              start_time: e.target.value,
                            })
                          }
                          required
                        />
                      </div>

                      <div>
                        <label>End Time</label>
                        <input
                          type="time"
                          value={newSchedule.end_time}
                          min={
                            newSchedule.start_time
                              ? (() => {
                                  const [hours, minutes] =
                                    newSchedule.start_time
                                      .split(":")
                                      .map(Number);

                                  const totalMinutes =
                                    hours * 60 + minutes + 60;

                                  if (totalMinutes >= 1440) {
                                    return "23:59";
                                  }

                                  const newHours = Math.floor(
                                    totalMinutes / 60
                                  );

                                  const newMinutes = totalMinutes % 60;

                                  return `${String(newHours).padStart(
                                    2,
                                    "0"
                                  )}:${String(newMinutes).padStart(2, "0")}`;
                                })()
                              : ""
                          }
                          onChange={(e) =>
                            setNewSchedule({
                              ...newSchedule,
                              end_time: e.target.value,
                            })
                          }
                          required
                        />
                      </div>
                    </div>

                    <div className="schedule-form-actions">
                      <button
                        type="button"
                        className="secondary-button"
                        onClick={() => {
                          setShowScheduleForm(false);
                          setEditingScheduleId(null);
                        }}
                      >
                        Cancel
                      </button>

                      <button type="submit" className="primary-button">
                        Save Lesson
                      </button>
                    </div>
                  </form>
                </div>
              )}

              <div className="schedule-week-header">
                <h2>Weekly Timetable</h2>

                <button
                  className="secondary-button"
                  onClick={fetchSchedules}
                  disabled={loadingSchedules}
                >
                  ↻ Refresh
                </button>
              </div>

              {schedulesError && (
                <div className="error-message">{schedulesError}</div>
              )}

              {loadingSchedules ? (
                <p>Loading schedules...</p>
              ) : (
                <div className="schedule-week-grid">
                  {[
                    "Monday",
                    "Tuesday",
                    "Wednesday",
                    "Thursday",
                    "Friday",
                    "Saturday",
                    "Sunday",
                  ].map((day) => {
                    const dayLessons = schedules
                      .filter(
                        (s) =>
                          String(s.day_of_week).toLowerCase() ===
                          day.toLowerCase()
                      )
                      .sort((a, b) =>
                        String(a.start_time).localeCompare(
                          String(b.start_time)
                        )
                      );

                    return (
                      <div className="schedule-day-card" key={day}>
                        <div className="schedule-day-header">
                          <h3>{day}</h3>
                          <span>{dayLessons.length} lessons</span>
                        </div>

                        {dayLessons.length === 0 ? (
                          <p className="schedule-empty-day">
                            No lessons scheduled
                          </p>
                        ) : (
                          <div className="schedule-lessons-list">
                            {dayLessons.map((lesson) => {
                              const classInfo = classes.find(
                                (c) => Number(c.id) === Number(lesson.class_id)
                              );

                              const subjectInfo = subjects.find(
                                (s) =>
                                  Number(s.id) === Number(lesson.subject_id)
                              );

                              const teacherInfo = teachers.find(
                                (t) =>
                                  Number(t.id) === Number(lesson.teacher_id)
                              );

                              return (
                                <div
                                  className="schedule-lesson-card"
                                  key={lesson.id}
                                >
                                  <div className="schedule-lesson-time">
                                    {lesson.start_time} – {lesson.end_time}
                                  </div>

                                  <h4>{subjectInfo?.name || "Subject"}</h4>

                                  <p>
                                    Class: {classInfo?.name || "Unknown class"}
                                  </p>

                                  <p>
                                    Teacher:{" "}
                                    {teacherInfo
                                      ? `${
                                          teacherInfo.first_name || ""
                                        } ${
                                          teacherInfo.last_name || ""
                                        }`.trim()
                                      : "Not assigned"}
                                  </p>

                                  {canManageSchool && (
                                    <div className="schedule-lesson-actions">
                                      <button
                                        className="schedule-edit-button"
                                        onClick={() => editSchedule(lesson)}
                                      >
                                        Edit
                                      </button>

                                      <button
                                        className="schedule-delete-button"
                                        onClick={() =>
                                          deleteSchedule(lesson.id)
                                        }
                                      >
                                        Delete
                                      </button>
                                    </div>
                                  )}
                                </div>
                              );
                            })}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* =========================
              HOMEWORKS MODULE
          ========================= */}
          {activeMenu === "Homeworks" && (
            <div className="module-container">
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>
                  <h1>Homeworks</h1>
                  <p className="welcome-description">
                    Publish homework instructions and deadlines for each class.
                  </p>
                </div>

                {canManageAcademic && (
                  <button
                    className="primary-btn"
                    onClick={() => {
                      setEditingHomeworkId(null);
                      setHomeworkForm(emptyHomeworkForm);
                      setHomeworkMessage("");
                      setShowHomeworkForm((value) => !value);
                      fetchClasses();
                      fetchSubjects();
                    }}
                  >
                    + Add Homework
                  </button>
                )}
              </div>

              {homeworkMessage && (
                <p
                  className={
                    homeworkMessage.toLowerCase().includes("successfully")
                      ? "success-message"
                      : "error-message"
                  }
                >
                  {homeworkMessage}
                </p>
              )}

              {showHomeworkForm && canManageAcademic && (
                <div className="content-card">
                  <h3>
                    {editingHomeworkId ? "Edit Homework" : "New Homework"}
                  </h3>

                  <form
                    className="form-grid"
                    onSubmit={async (e) => {
                      e.preventDefault();

                      if (
                        !homeworkForm.class_id ||
                        !homeworkForm.subject_id ||
                        !homeworkForm.title.trim() ||
                        !homeworkForm.instructions.trim() ||
                        !homeworkForm.deadline
                      ) {
                        setHomeworkMessage(
                          "Please complete all required fields."
                        );
                        return;
                      }

                      const deadlineDate = new Date(homeworkForm.deadline);

                      if (Number.isNaN(deadlineDate.getTime())) {
                        setHomeworkMessage("Please enter a valid deadline.");
                        return;
                      }

                      const chosenClass = classes.find(
                        (c) => Number(c.id) === Number(homeworkForm.class_id)
                      );
                      const chosenSubject = subjects.find(
                        (sub) =>
                          Number(sub.id) === Number(homeworkForm.subject_id)
                      );
                      if (
                        !chosenClass ||
                        !chosenSubject ||
                        Number(chosenClass.establishment_id) !==
                          Number(chosenSubject.establishment_id)
                      ) {
                        setHomeworkMessage(
                          "The selected class and subject must belong to the same establishment."
                        );
                        return;
                      }

                      setSavingHomework(true);
                      setHomeworkMessage("");

                      try {
                        const payload = {
                          class_id: Number(homeworkForm.class_id),
                          subject_id: Number(homeworkForm.subject_id),
                          title: homeworkForm.title.trim(),
                          instructions: homeworkForm.instructions.trim(),
                          deadline: deadlineDate.toISOString(),
                        };

                        const response = await apiFetch(
                          editingHomeworkId
                            ? `/homeworks/${editingHomeworkId}`
                            : "/homeworks",
                          {
                            method: editingHomeworkId ? "PUT" : "POST",
                            headers: {
                              "Content-Type": "application/json",
                            },
                            body: JSON.stringify(payload),
                          }
                        );

                        if (!response.ok) {
                          const data = await response.json().catch(() => ({}));

                          throw new Error(
                            typeof data.detail === "string"
                              ? data.detail
                              : JSON.stringify(
                                  data.detail || "Unable to save homework."
                                )
                          );
                        }

                        await fetchHomeworks();

                        setShowHomeworkForm(false);
                        setEditingHomeworkId(null);
                        setHomeworkForm(emptyHomeworkForm);
                        setHomeworkMessage("Homework saved successfully.");
                      } catch (error) {
                        setHomeworkMessage(
                          error.message || "Unable to save homework."
                        );
                      } finally {
                        setSavingHomework(false);
                      }
                    }}
                  >
                    <div>
                      <label>Class</label>
                      <select
                        value={homeworkForm.class_id}
                        onChange={(e) =>
                          setHomeworkForm({
                            ...homeworkForm,
                            class_id: e.target.value,
                            subject_id: "",
                          })
                        }
                        required
                      >
                        <option value="">Select class</option>

                        {classes.map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.name}
                            {userRole === "super_admin"
                              ? ` (${getEstablishmentName(
                                  item.establishment_id
                                )})`
                              : ""}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label>Subject</label>
                      <select
                        value={homeworkForm.subject_id}
                        onChange={(e) =>
                          setHomeworkForm({
                            ...homeworkForm,
                            subject_id: e.target.value,
                          })
                        }
                        required
                      >
                        <option value="">Select subject</option>

                        {subjects
                          .filter((item) => {
                            const selectedCls = classes.find(
                              (c) =>
                                Number(c.id) === Number(homeworkForm.class_id)
                            );
                            return (
                              !selectedCls ||
                              Number(item.establishment_id) ===
                                Number(selectedCls.establishment_id)
                            );
                          })
                          .map((item) => (
                            <option key={item.id} value={item.id}>
                              {item.name}
                            </option>
                          ))}
                      </select>
                    </div>

                    <div>
                      <label>Title</label>
                      <input
                        value={homeworkForm.title}
                        onChange={(e) =>
                          setHomeworkForm({
                            ...homeworkForm,
                            title: e.target.value,
                          })
                        }
                        placeholder="Homework title"
                        required
                      />
                    </div>

                    <div>
                      <label>Deadline</label>
                      <input
                        type="datetime-local"
                        value={homeworkForm.deadline}
                        onChange={(e) =>
                          setHomeworkForm({
                            ...homeworkForm,
                            deadline: e.target.value,
                          })
                        }
                        required
                      />
                    </div>

                    <div className="form-full-width">
                      <label>Instructions</label>
                      <textarea
                        value={homeworkForm.instructions}
                        onChange={(e) =>
                          setHomeworkForm({
                            ...homeworkForm,
                            instructions: e.target.value,
                          })
                        }
                        placeholder="Write the homework instructions..."
                        rows="4"
                        required
                      />
                    </div>

                    <div className="form-actions">
                      <button
                        className="primary-btn"
                        type="submit"
                        disabled={savingHomework}
                      >
                        {savingHomework ? "Saving..." : "Save Homework"}
                      </button>

                      <button
                        type="button"
                        className="secondary-button"
                        onClick={() => {
                          setShowHomeworkForm(false);
                          setEditingHomeworkId(null);
                          setHomeworkForm(emptyHomeworkForm);
                          setHomeworkMessage("");
                        }}
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                </div>
              )}

              <div className="content-card">
                <div className="panel-header">
                  <div>
                    <h3>Published Homeworks</h3>
                    <p>Homework assigned to your visible classes</p>
                  </div>

                  <button
                    className="secondary-button"
                    onClick={fetchHomeworks}
                    disabled={loadingHomeworks}
                  >
                    ↻ Refresh
                  </button>
                </div>

                {loadingHomeworks ? (
                  <p>Loading homeworks...</p>
                ) : homeworksError ? (
                  <p className="error-message">{homeworksError}</p>
                ) : homeworks.length === 0 ? (
                  <p className="empty-message">
                    No homework has been published yet.
                  </p>
                ) : (
                  <div className="student-table-container">
                    <table className="student-table">
                      <thead>
                        <tr>
                          <th>Title</th>
                          <th>Class</th>
                          <th>Subject</th>
                          <th>Deadline</th>
                          {canManageAcademic && <th>Actions</th>}
                        </tr>
                      </thead>

                      <tbody>
                        {homeworks.map((item) => {
                          const classInfo = classes.find(
                            (x) => Number(x.id) === Number(item.class_id)
                          );

                          const subjectInfo = subjects.find(
                            (x) => Number(x.id) === Number(item.subject_id)
                          );

                          return (
                            <tr key={item.id}>
                              <td>
                                <strong>{item.title}</strong>
                                <div>{item.instructions}</div>
                              </td>

                              <td>
                                {classInfo?.name || `#${item.class_id}`}
                              </td>

                              <td>
                                {subjectInfo?.name || `#${item.subject_id}`}
                              </td>

                              <td>
                                {item.deadline
                                  ? new Date(item.deadline).toLocaleString()
                                  : "—"}
                              </td>

                              {canManageAcademic && (
                                <td>
                                  <button
                                    className="action-button"
                                    onClick={() => {
                                      setEditingHomeworkId(item.id);

                                      setHomeworkForm({
                                        class_id: String(item.class_id),
                                        subject_id: String(item.subject_id),
                                        title: item.title || "",
                                        instructions: item.instructions || "",
                                        deadline: toDateTimeLocal(
                                          item.deadline
                                        ),
                                      });

                                      setHomeworkMessage("");
                                      setShowHomeworkForm(true);
                                    }}
                                  >
                                    Edit
                                  </button>

                                  <button
                                    className="action-button delete-button"
                                    onClick={async () => {
                                      if (
                                        !window.confirm(
                                          "Delete this homework?"
                                        )
                                      ) {
                                        return;
                                      }

                                      try {
                                        const response = await apiFetch(
                                          `/homeworks/${item.id}`,
                                          {
                                            method: "DELETE",
                                          }
                                        );

                                        if (!response.ok) {
                                          const data = await response
                                            .json()
                                            .catch(() => ({}));

                                          throw new Error(
                                            typeof data.detail === "string"
                                              ? data.detail
                                              : JSON.stringify(
                                                  data.detail ||
                                                    "Unable to delete homework."
                                                )
                                          );
                                        }

                                        await fetchHomeworks();

                                        setHomeworkMessage(
                                          "Homework deleted successfully."
                                        );
                                      } catch (error) {
                                        setHomeworkMessage(
                                          error.message ||
                                            "Unable to delete homework."
                                        );
                                      }
                                    }}
                                  >
                                    Delete
                                  </button>
                                </td>
                              )}
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* =========================
              ASSESSMENTS MODULE
          ========================= */}
          {activeMenu === "Assessments" && (
            <div className="module-container">
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>
                  <h1>Assessments</h1>
                  <p className="welcome-description">
                    Plan controls, exams and oral assessments.
                  </p>
                </div>

                {canManageAcademic && (
                  <button
                    className="primary-btn"
                    onClick={() => {
                      setEditingAssessmentId(null);
                      setAssessmentForm(emptyAssessmentForm);
                      setAssessmentMessage("");
                      setShowAssessmentForm((value) => !value);
                      fetchClasses();
                      fetchSubjects();
                    }}
                  >
                    + Add Assessment
                  </button>
                )}
              </div>

              {assessmentMessage && (
                <p
                  className={
                    assessmentMessage.toLowerCase().includes("successfully")
                      ? "success-message"
                      : "error-message"
                  }
                >
                  {assessmentMessage}
                </p>
              )}

              {showAssessmentForm && canManageAcademic && (
                <div className="content-card">
                  <h3>
                    {editingAssessmentId
                      ? "Edit Assessment"
                      : "New Assessment"}
                  </h3>

                  <form
                    className="form-grid"
                    onSubmit={async (e) => {
                      e.preventDefault();

                      if (
                        !assessmentForm.class_id ||
                        !assessmentForm.subject_id ||
                        !assessmentForm.title.trim() ||
                        !assessmentForm.assessment_type ||
                        !assessmentForm.scheduled_at
                      ) {
                        setAssessmentMessage(
                          "Please complete all required fields."
                        );
                        return;
                      }

                      const scheduledDate = new Date(
                        assessmentForm.scheduled_at
                      );

                      if (Number.isNaN(scheduledDate.getTime())) {
                        setAssessmentMessage(
                          "Please enter a valid assessment date."
                        );
                        return;
                      }

                      let duration = null;

                      if (assessmentForm.duration_minutes !== "") {
                        duration = Number(assessmentForm.duration_minutes);

                        if (!Number.isInteger(duration) || duration <= 0) {
                          setAssessmentMessage(
                            "Duration must be a positive whole number."
                          );
                          return;
                        }
                      }

                      setSavingAssessment(true);
                      setAssessmentMessage("");

                      try {
                        const payload = {
                          class_id: Number(assessmentForm.class_id),
                          subject_id: Number(assessmentForm.subject_id),
                          title: assessmentForm.title.trim(),
                          assessment_type: assessmentForm.assessment_type,
                          scheduled_at: scheduledDate.toISOString(),
                          duration_minutes: duration,
                          description:
                            assessmentForm.description.trim() || null,
                        };

                        const response = await apiFetch(
                          editingAssessmentId
                            ? `/assessments/${editingAssessmentId}`
                            : "/assessments",
                          {
                            method: editingAssessmentId ? "PUT" : "POST",
                            headers: {
                              "Content-Type": "application/json",
                            },
                            body: JSON.stringify(payload),
                          }
                        );

                        if (!response.ok) {
                          const data = await response
                            .json()
                            .catch(() => ({}));

                          throw new Error(
                            typeof data.detail === "string"
                              ? data.detail
                              : JSON.stringify(
                                  data.detail || "Unable to save assessment."
                                )
                          );
                        }

                        await fetchAssessments();

                        setShowAssessmentForm(false);
                        setEditingAssessmentId(null);
                        setAssessmentForm(emptyAssessmentForm);
                        setAssessmentMessage(
                          "Assessment saved successfully."
                        );
                      } catch (error) {
                        setAssessmentMessage(
                          error.message || "Unable to save assessment."
                        );
                      } finally {
                        setSavingAssessment(false);
                      }
                    }}
                  >
                    <div>
                      <label>Class</label>
                      <select
                        value={assessmentForm.class_id}
                        onChange={(e) =>
                          setAssessmentForm({
                            ...assessmentForm,
                            class_id: e.target.value,
                            subject_id: "",
                          })
                        }
                        required
                      >
                        <option value="">Select class</option>

                        {classes.map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.name}
                            {userRole === "super_admin"
                              ? ` (${getEstablishmentName(
                                  item.establishment_id
                                )})`
                              : ""}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label>Subject</label>
                      <select
                        value={assessmentForm.subject_id}
                        onChange={(e) =>
                          setAssessmentForm({
                            ...assessmentForm,
                            subject_id: e.target.value,
                          })
                        }
                        required
                      >
                        <option value="">Select subject</option>

                        {subjects
                          .filter((item) => {
                            const selectedCls = classes.find(
                              (c) =>
                                Number(c.id) === Number(assessmentForm.class_id)
                            );
                            return (
                              !selectedCls ||
                              Number(item.establishment_id) ===
                                Number(selectedCls.establishment_id)
                            );
                          })
                          .map((item) => (
                            <option key={item.id} value={item.id}>
                              {item.name}
                            </option>
                          ))}
                      </select>
                    </div>

                    <div>
                      <label>Title</label>
                      <input
                        value={assessmentForm.title}
                        onChange={(e) =>
                          setAssessmentForm({
                            ...assessmentForm,
                            title: e.target.value,
                          })
                        }
                        placeholder="Assessment title"
                        required
                      />
                    </div>

                    <div>
                      <label>Type</label>
                      <select
                        value={assessmentForm.assessment_type}
                        onChange={(e) =>
                          setAssessmentForm({
                            ...assessmentForm,
                            assessment_type: e.target.value,
                          })
                        }
                        required
                      >
                        <option value="control">Control</option>
                        <option value="exam">Exam</option>
                        <option value="oral">Oral</option>
                      </select>
                    </div>

                    <div>
                      <label>Date and time</label>
                      <input
                        type="datetime-local"
                        value={assessmentForm.scheduled_at}
                        onChange={(e) =>
                          setAssessmentForm({
                            ...assessmentForm,
                            scheduled_at: e.target.value,
                          })
                        }
                        required
                      />
                    </div>

                    <div>
                      <label>Duration (minutes)</label>
                      <input
                        type="number"
                        min="1"
                        step="1"
                        value={assessmentForm.duration_minutes}
                        onChange={(e) =>
                          setAssessmentForm({
                            ...assessmentForm,
                            duration_minutes: e.target.value,
                          })
                        }
                        placeholder="Optional"
                      />
                    </div>

                    <div className="form-full-width">
                      <label>Description</label>
                      <textarea
                        rows="3"
                        value={assessmentForm.description}
                        onChange={(e) =>
                          setAssessmentForm({
                            ...assessmentForm,
                            description: e.target.value,
                          })
                        }
                        placeholder="Additional information (optional)"
                      />
                    </div>

                    <div className="form-actions">
                      <button
                        className="primary-btn"
                        type="submit"
                        disabled={savingAssessment}
                      >
                        {savingAssessment ? "Saving..." : "Save Assessment"}
                      </button>

                      <button
                        type="button"
                        className="secondary-button"
                        onClick={() => {
                          setShowAssessmentForm(false);
                          setEditingAssessmentId(null);
                          setAssessmentForm(emptyAssessmentForm);
                          setAssessmentMessage("");
                        }}
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                </div>
              )}

              <div className="content-card">
                <div className="panel-header">
                  <div>
                    <h3>Scheduled Assessments</h3>
                    <p>Upcoming and previously planned assessments</p>
                  </div>

                  <button
                    className="secondary-button"
                    onClick={fetchAssessments}
                    disabled={loadingAssessments}
                  >
                    ↻ Refresh
                  </button>
                </div>

                {loadingAssessments ? (
                  <p>Loading assessments...</p>
                ) : assessmentsError ? (
                  <p className="error-message">{assessmentsError}</p>
                ) : assessments.length === 0 ? (
                  <p className="empty-message">
                    No assessments have been scheduled yet.
                  </p>
                ) : (
                  <div className="student-table-container">
                    <table className="student-table">
                      <thead>
                        <tr>
                          <th>Title</th>
                          <th>Type</th>
                          <th>Class</th>
                          <th>Subject</th>
                          <th>Date</th>
                          <th>Duration</th>
                          {canManageAcademic && <th>Actions</th>}
                        </tr>
                      </thead>

                      <tbody>
                        {assessments.map((item) => {
                          const classInfo = classes.find(
                            (x) => Number(x.id) === Number(item.class_id)
                          );

                          const subjectInfo = subjects.find(
                            (x) => Number(x.id) === Number(item.subject_id)
                          );

                          return (
                            <tr key={item.id}>
                              <td>
                                <strong>{item.title}</strong>

                                {item.description && (
                                  <div>{item.description}</div>
                                )}
                              </td>

                              <td>{item.assessment_type || "—"}</td>

                              <td>
                                {classInfo?.name || `#${item.class_id}`}
                              </td>

                              <td>
                                {subjectInfo?.name || `#${item.subject_id}`}
                              </td>

                              <td>
                                {item.scheduled_at
                                  ? new Date(
                                      item.scheduled_at
                                    ).toLocaleString()
                                  : "—"}
                              </td>

                              <td>
                                {item.duration_minutes
                                  ? `${item.duration_minutes} min`
                                  : "—"}
                              </td>

                              {canManageAcademic && (
                                <td>
                                  <button
                                    className="action-button"
                                    onClick={() => {
                                      setEditingAssessmentId(item.id);

                                      setAssessmentForm({
                                        class_id: String(item.class_id),
                                        subject_id: String(item.subject_id),
                                        title: item.title || "",
                                        assessment_type:
                                          item.assessment_type || "control",
                                        scheduled_at: toDateTimeLocal(
                                          item.scheduled_at
                                        ),
                                        duration_minutes:
                                          item.duration_minutes
                                            ? String(item.duration_minutes)
                                            : "",
                                        description: item.description || "",
                                      });

                                      setAssessmentMessage("");
                                      setShowAssessmentForm(true);
                                    }}
                                  >
                                    Edit
                                  </button>

                                  <button
                                    className="action-button delete-button"
                                    onClick={async () => {
                                      if (
                                        !window.confirm(
                                          "Delete this assessment?"
                                        )
                                      ) {
                                        return;
                                      }

                                      try {
                                        const response = await apiFetch(
                                          `/assessments/${item.id}`,
                                          {
                                            method: "DELETE",
                                          }
                                        );

                                        if (!response.ok) {
                                          const data = await response
                                            .json()
                                            .catch(() => ({}));

                                          throw new Error(
                                            typeof data.detail === "string"
                                              ? data.detail
                                              : JSON.stringify(
                                                  data.detail ||
                                                    "Unable to delete assessment."
                                                )
                                          );
                                        }

                                        await fetchAssessments();

                                        setAssessmentMessage(
                                          "Assessment deleted successfully."
                                        );
                                      } catch (error) {
                                        setAssessmentMessage(
                                          error.message ||
                                            "Unable to delete assessment."
                                        );
                                      }
                                    }}
                                  >
                                    Delete
                                  </button>
                                </td>
                              )}
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* =========================
              SCHOOL CALENDAR MODULE
          ========================= */}
          {activeMenu === "Calendar" && (
            <div className="module-container">
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>
                  <h1>School Calendar</h1>
                  <p className="welcome-description">
                    View lessons, homework deadlines and assessment dates in one
                    place.
                  </p>
                </div>

                <button
                  type="button"
                  className="secondary-button"
                  onClick={fetchCalendar}
                  disabled={loadingCalendar}
                >
                  {loadingCalendar ? "Refreshing..." : "Refresh"}
                </button>
              </div>

              <div className="content-card">
                {loadingCalendar ? (
                  <p>Loading calendar...</p>
                ) : calendarError ? (
                  <p className="error-message">{calendarError}</p>
                ) : calendarEvents.length === 0 ? (
                  <p className="empty-message">
                    No calendar events are available.
                  </p>
                ) : (
                  <div className="student-table-container">
                    <table className="student-table">
                      <thead>
                        <tr>
                          <th>Event</th>
                          <th>Type</th>
                          <th>Class</th>
                          <th>Subject</th>
                          <th>Date / Day</th>
                          <th>Time</th>
                        </tr>
                      </thead>

                      <tbody>
                        {[...calendarEvents]
                          .sort((a, b) => {
                            const dateA =
                              a.event_date ||
                              a.deadline ||
                              a.scheduled_at ||
                              "";

                            const dateB =
                              b.event_date ||
                              b.deadline ||
                              b.scheduled_at ||
                              "";

                            return String(dateA).localeCompare(String(dateB));
                          })
                          .map((item, index) => {
                            const dateValue =
                              item.event_date ||
                              item.deadline ||
                              item.scheduled_at;

                            let dateLabel = item.day_of_week || "Weekly";

                            if (dateValue) {
                              const date = new Date(dateValue);

                              if (!isNaN(date.getTime())) {
                                if (
                                  /^\d{4}-\d{2}-\d{2}$/.test(String(dateValue))
                                ) {
                                  const [year, month, day] = String(dateValue)
                                    .split("-")
                                    .map(Number);

                                  dateLabel = new Date(
                                    year,
                                    month - 1,
                                    day
                                  ).toLocaleDateString();
                                } else {
                                  dateLabel = date.toLocaleString();
                                }
                              }
                            }

                            const timeLabel = item.start_time
                              ? `${item.start_time} - ${item.end_time || "—"}`
                              : item.duration_minutes
                              ? `${item.duration_minutes} min`
                              : "—";

                            const eventType =
                              item.event_type === "assessment"
                                ? `Assessment (${
                                    item.assessment_type || "General"
                                  })`
                                : item.event_type || "Event";

                            const className =
                              item.class_name ||
                              classes.find(
                                (x) => Number(x.id) === Number(item.class_id)
                              )?.name ||
                              "—";

                            const subjectName =
                              item.subject_name ||
                              subjects.find(
                                (x) => Number(x.id) === Number(item.subject_id)
                              )?.name ||
                              "—";

                            return (
                              <tr
                                key={
                                  item.event_id ??
                                  `${item.event_type || "event"}-${
                                    item.id ?? index
                                  }`
                                }
                              >
                                <td>
                                  <strong>
                                    {item.title || "Untitled Event"}
                                  </strong>

                                  {item.instructions && (
                                    <div>{item.instructions}</div>
                                  )}
                                </td>

                                <td>{eventType}</td>
                                <td>{className}</td>
                                <td>{subjectName}</td>
                                <td>{dateLabel}</td>
                                <td>{timeLabel}</td>
                              </tr>
                            );
                          })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* =========================
              FEES & PAYMENTS MODULE
          ========================= */}
          {activeMenu === "Fees & Payments" && canManageSchool && (
            <div className="module-container fees-payments-module">
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">FINANCIAL MANAGEMENT</p>
                  <h1>Fees & Payments</h1>
                  <p className="welcome-description">
                    Manage school fees and student payments.
                  </p>
                </div>
              </div>

              <div className="stats-grid">
                <div className="stat-card">
                  <h3>Total Fee Types Value</h3>
                  <h2>{Number(totalFees || 0).toFixed(2)}</h2>
                </div>

                <div className="stat-card">
                  <h3>Total Paid</h3>
                  <h2>{Number(totalPaid || 0).toFixed(2)}</h2>
                </div>

                <div className="stat-card">
                  <h3>Payment Records</h3>
                  <h2>{Number(totalPayments || 0)}</h2>
                </div>
              </div>

              {/* FEES TABLE */}
              <div className="content-card profile-card">
                <div className="panel-header">
                  <div>
                    <h3>Fee Types</h3>
                    <p>Manage the fees of your establishment</p>
                  </div>

                  {canManageSchool && (
                    <button
                      type="button"
                      className="primary-btn"
                      onClick={() => {
                        setEditingFeeId(null);
                        setFeeForm(emptyFeeForm);
                        setFeeFormMessage("");
                        setShowFeeForm(true);
                      }}
                    >
                      + Add Fee
                    </button>
                  )}
                </div>

                {canManageSchool && showFeeForm && (
                  <form
                    className="form-grid"
                    onSubmit={async (e) => {
                      e.preventDefault();

                      const feeName = feeForm.name.trim();
                      const feeAmount = Number(feeForm.amount);

                      if (
                        !feeName ||
                        !Number.isFinite(feeAmount) ||
                        feeAmount <= 0
                      ) {
                        setFeeFormMessage(
                          "Please enter a valid fee name and amount."
                        );
                        return;
                      }

                      setSavingFee(true);
                      setFeeFormMessage("");

                      try {
                        const endpoint = editingFeeId
                          ? `/fees/${editingFeeId}`
                          : "/fees";

                        const response = await apiFetch(endpoint, {
                          method: editingFeeId ? "PUT" : "POST",
                          headers: {
                            "Content-Type": "application/json",
                          },
                          body: JSON.stringify({
                            establishment_id: Number(feeForm.establishment_id),
                            name: feeName,
                            amount: feeAmount,
                          }),
                        });

                        if (!response.ok) {
                          const data = await response.json().catch(() => ({}));

                          throw new Error(
                            typeof data.detail === "string"
                              ? data.detail
                              : JSON.stringify(
                                  data.detail || "Unable to save fee."
                                )
                          );
                        }

                        await fetchFees();

                        setShowFeeForm(false);
                        setFeeForm(emptyFeeForm);
                        setEditingFeeId(null);
                        setFeeFormMessage("");
                      } catch (error) {
                        console.error(error);

                        setFeeFormMessage(
                          error.message ||
                            "Unable to save fee. Please try again."
                        );
                      } finally {
                        setSavingFee(false);
                      }
                    }}
                  >
                    {currentUser?.role === "super_admin" && (
                      <div>
                        <label>Establishment *</label>
                        <select
                          value={feeForm.establishment_id}
                          onChange={(e) =>
                            setFeeForm({
                              ...feeForm,
                              establishment_id: e.target.value,
                            })
                          }
                          required
                        >
                          <option value="">Select establishment</option>
                          {establishments.map((est) => (
                            <option key={est.id} value={est.id}>
                              {est.name}
                            </option>
                          ))}
                        </select>
                      </div>
                    )}

                    <div>
                      <label>Fee Name</label>
                      <input
                        type="text"
                        value={feeForm.name}
                        onChange={(e) =>
                          setFeeForm({
                            ...feeForm,
                            name: e.target.value,
                          })
                        }
                        placeholder="Example: Registration Fee"
                        required
                      />
                    </div>

                    <div>
                      <label>Amount</label>
                      <input
                        type="number"
                        min="0.01"
                        step="0.01"
                        value={feeForm.amount}
                        onChange={(e) =>
                          setFeeForm({
                            ...feeForm,
                            amount: e.target.value,
                          })
                        }
                        placeholder="Enter amount"
                        required
                      />
                    </div>

                    {feeFormMessage && (
                      <p className="error-message">{feeFormMessage}</p>
                    )}

                    <div>
                      <button type="submit" disabled={savingFee}>
                        {savingFee
                          ? "Saving..."
                          : editingFeeId
                          ? "Update Fee"
                          : "Save Fee"}
                      </button>

                      <button
                        type="button"
                        onClick={() => {
                          setShowFeeForm(false);
                          setEditingFeeId(null);
                          setFeeForm(emptyFeeForm);
                          setFeeFormMessage("");
                        }}
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                )}

                {loadingFees ? (
                  <p>Loading fees...</p>
                ) : feesError ? (
                  <p className="error-message">{feesError}</p>
                ) : fees.length === 0 ? (
                  <p className="empty-message">No fees found.</p>
                ) : (
                  <div className="student-table-container">
                    <table className="student-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Fee Name</th>
                          <th>Amount</th>
                          {userRole === "super_admin" && <th>Establishment</th>}
                          {canManageSchool && <th>Actions</th>}
                        </tr>
                      </thead>

                      <tbody>
                        {fees.map((fee) => (
                          <tr key={fee.id}>
                            <td>{fee.id}</td>
                            <td>{fee.name}</td>
                            <td>{Number(fee.amount || 0).toFixed(2)}</td>
                            {userRole === "super_admin" && (
                              <td>
                                {getEstablishmentName(fee.establishment_id)}
                              </td>
                            )}

                            {canManageSchool && (
                              <td>
                                <button
                                  type="button"
                                  onClick={() => {
                                    setEditingFeeId(fee.id);

                                    setFeeForm({
                                      establishment_id: String(
                                        fee.establishment_id ?? ""
                                      ),
                                      name: fee.name || "",
                                      amount: String(fee.amount ?? ""),
                                    });

                                    setFeeFormMessage("");
                                    setShowFeeForm(true);
                                  }}
                                >
                                  Edit
                                </button>

                                <button
                                  type="button"
                                  disabled={deletingFeeId === fee.id}
                                  onClick={async () => {
                                    if (
                                      !window.confirm(
                                        "Are you sure you want to delete this fee?"
                                      )
                                    ) {
                                      return;
                                    }

                                    setDeletingFeeId(fee.id);

                                    try {
                                      const response = await apiFetch(
                                        `/fees/${fee.id}`,
                                        { method: "DELETE" }
                                      );

                                      if (!response.ok) {
                                        const data = await response
                                          .json()
                                          .catch(() => ({}));

                                        throw new Error(
                                          typeof data.detail === "string"
                                            ? data.detail
                                            : JSON.stringify(
                                                data.detail ||
                                                  "Unable to delete fee."
                                              )
                                        );
                                      }

                                      await fetchFees();
                                    } catch (error) {
                                      console.error(error);

                                      alert(
                                        error.message ||
                                          "Unable to delete fee. It may be linked to existing payments."
                                      );
                                    } finally {
                                      setDeletingFeeId(null);
                                    }
                                  }}
                                >
                                  {deletingFeeId === fee.id
                                    ? "Deleting..."
                                    : "Delete"}
                                </button>
                              </td>
                            )}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* PAYMENTS TABLE */}
              <div className="content-card">
                <div className="panel-header">
                  <div>
                    <h3>Student Payments</h3>
                    <p>Track all registered payments</p>
                  </div>

                  {canManageSchool && (
                    <button
                      type="button"
                      className="primary-btn"
                      onClick={() => {
                        setEditingPaymentId(null);
                        setPaymentForm(emptyPaymentForm);
                        setPaymentFormMessage("");
                        setShowPaymentForm(true);
                      }}
                    >
                      + Record Payment
                    </button>
                  )}
                </div>

                {canManageSchool && showPaymentForm && (
                  <form
                    className="form-grid"
                    onSubmit={async (e) => {
                      e.preventDefault();

                      const paymentAmount = Number(paymentForm.amount);

                      if (
                        !paymentForm.student_id ||
                        !paymentForm.fee_id ||
                        !paymentForm.payment_date ||
                        !Number.isFinite(paymentAmount) ||
                        paymentAmount <= 0
                      ) {
                        setPaymentFormMessage(
                          "Please complete all fields with valid values."
                        );
                        return;
                      }

                      setSavingPayment(true);
                      setPaymentFormMessage("");

                      try {
                        const endpoint = editingPaymentId
                          ? `/payments/${editingPaymentId}`
                          : "/payments";

                        const response = await apiFetch(endpoint, {
                          method: editingPaymentId ? "PUT" : "POST",
                          headers: {
                            "Content-Type": "application/json",
                          },
                          body: JSON.stringify({
                            student_id: Number(paymentForm.student_id),
                            fee_id: Number(paymentForm.fee_id),
                            amount: paymentAmount,
                            payment_date: paymentForm.payment_date,
                            status: paymentForm.status,
                          }),
                        });

                        if (!response.ok) {
                          const data = await response.json().catch(() => ({}));

                          throw new Error(
                            typeof data.detail === "string"
                              ? data.detail
                              : JSON.stringify(
                                  data.detail || "Unable to save payment."
                                )
                          );
                        }

                        await fetchPayments();

                        setShowPaymentForm(false);
                        setPaymentForm(emptyPaymentForm);
                        setEditingPaymentId(null);
                        setPaymentFormMessage("");
                      } catch (error) {
                        console.error(error);

                        setPaymentFormMessage(
                          error.message ||
                            "Unable to save payment. Please try again."
                        );
                      } finally {
                        setSavingPayment(false);
                      }
                    }}
                  >
                    <div>
                      <label>Student</label>
                      <select
                        value={paymentForm.student_id}
                        onChange={(e) =>
                          setPaymentForm({
                            ...paymentForm,
                            student_id: e.target.value,
                            fee_id: "",
                          })
                        }
                        required
                      >
                        <option value="">Select Student</option>

                        {students.map((student) => (
                          <option key={student.id} value={student.id}>
                            {formatStudentName(student)}
                            {userRole === "super_admin"
                              ? ` (${getEstablishmentName(
                                  student.establishment_id
                                )})`
                              : ""}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div>
                      <label>Fee</label>
                      <select
                        value={paymentForm.fee_id}
                        onChange={(e) =>
                          setPaymentForm({
                            ...paymentForm,
                            fee_id: e.target.value,
                          })
                        }
                        required
                      >
                        <option value="">Select Fee</option>

                        {fees
                          .filter((fee) => {
                            const selectedSt = students.find(
                              (s) =>
                                Number(s.id) === Number(paymentForm.student_id)
                            );
                            return (
                              !selectedSt ||
                              Number(fee.establishment_id) ===
                                Number(selectedSt.establishment_id)
                            );
                          })
                          .map((fee) => (
                            <option key={fee.id} value={fee.id}>
                              {fee.name} - {Number(fee.amount || 0).toFixed(2)}
                            </option>
                          ))}
                      </select>
                    </div>

                    <div>
                      <label>Amount</label>
                      <input
                        type="number"
                        min="0.01"
                        step="0.01"
                        value={paymentForm.amount}
                        onChange={(e) =>
                          setPaymentForm({
                            ...paymentForm,
                            amount: e.target.value,
                          })
                        }
                        placeholder="Enter amount"
                        required
                      />
                    </div>

                    <div>
                      <label>Payment Date</label>
                      <input
                        type="date" 
                        min="2026-01-01"
                        max="2027-12-31"
                        value={paymentForm.payment_date}
                        onChange={(e) =>
                          setPaymentForm({
                            ...paymentForm,
                            payment_date: e.target.value,
                          })
                        }
                        required
                      />
                    </div>

                    <div>
                      <label>Status</label>
                      <select
                        value={paymentForm.status}
                        onChange={(e) =>
                          setPaymentForm({
                            ...paymentForm,
                            status: e.target.value,
                          })
                        }
                      >
                        <option value="paid">Paid</option>
                        <option value="pending">Pending</option>
                        <option value="cancelled">Cancelled</option>
                      </select>
                    </div>

                    {paymentFormMessage && (
                      <p className="error-message">{paymentFormMessage}</p>
                    )}

                    <div>
                      <button type="submit" disabled={savingPayment}>
                        {savingPayment
                          ? "Saving..."
                          : editingPaymentId
                          ? "Update Payment"
                          : "Save Payment"}
                      </button>

                      <button
                        type="button"
                        onClick={() => {
                          setShowPaymentForm(false);
                          setEditingPaymentId(null);
                          setPaymentForm(emptyPaymentForm);
                          setPaymentFormMessage("");
                        }}
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                )}

                {loadingPayments ? (
                  <p>Loading payments...</p>
                ) : paymentsError ? (
                  <p className="error-message">{paymentsError}</p>
                ) : payments.length === 0 ? (
                  <p className="empty-message">No payments found.</p>
                ) : (
                  <div className="student-table-container">
                    <table className="student-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Student</th>
                          <th>Fee</th>
                          <th>Amount</th>
                          <th>Date</th>
                          <th>Status</th>
                          {canManageSchool && <th>Actions</th>}
                        </tr>
                      </thead>

                      <tbody>
                        {payments.map((payment) => {
                          const st = students.find(
                            (s) => Number(s.id) === Number(payment.student_id)
                          );

                          return (
                            <tr key={payment.id}>
                              <td>{payment.id}</td>

                              <td>
                                {st
                                  ? formatStudentName(st)
                                  : `Student #${payment.student_id}`}
                              </td>

                              <td>
                                {fees.find(
                                  (f) => Number(f.id) === Number(payment.fee_id)
                                )?.name || `Fee #${payment.fee_id}`}
                              </td>

                              <td>{Number(payment.amount || 0).toFixed(2)}</td>
                              <td>{payment.payment_date || "—"}</td>
                              <td>{payment.status || "—"}</td>

                              {canManageSchool && (
                                <td>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setEditingPaymentId(payment.id);

                                      setPaymentForm({
                                        student_id: String(payment.student_id),
                                        fee_id: String(payment.fee_id),
                                        amount: String(payment.amount),
                                        payment_date:
                                          payment.payment_date || "",
                                        status: payment.status || "pending",
                                      });

                                      setPaymentFormMessage("");
                                      setShowPaymentForm(true);
                                    }}
                                  >
                                    Edit
                                  </button>

                                  <button
                                    type="button"
                                    disabled={deletingPaymentId === payment.id}
                                    onClick={async () => {
                                      if (
                                        !window.confirm(
                                          "Are you sure you want to delete this payment?"
                                        )
                                      ) {
                                        return;
                                      }

                                      setDeletingPaymentId(payment.id);

                                      try {
                                        const response = await apiFetch(
                                          `/payments/${payment.id}`,
                                          { method: "DELETE" }
                                        );

                                        if (!response.ok) {
                                          const data = await response
                                            .json()
                                            .catch(() => ({}));

                                          throw new Error(
                                            typeof data.detail === "string"
                                              ? data.detail
                                              : JSON.stringify(
                                                  data.detail ||
                                                    "Unable to delete payment."
                                                )
                                          );
                                        }

                                        await fetchPayments();
                                      } catch (error) {
                                        console.error(error);

                                        alert(
                                          error.message ||
                                            "Unable to delete payment."
                                        );
                                      } finally {
                                        setDeletingPaymentId(null);
                                      }
                                    }}
                                  >
                                    {deletingPaymentId === payment.id
                                      ? "Deleting..."
                                      : "Delete"}
                                  </button>
                                </td>
                              )}
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* USERS MODULE */}
          {activeMenu === "Users" && (
            <div className="module-container">
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACCOUNT MANAGEMENT</p>
                  <h1>Users</h1>
                  <p className="welcome-description">
                    Create and manage login accounts for your school.
                  </p>
                </div>
              </div>

              <div className="content-card">
                <h3>
                  {editingUserId ? "Edit User Account" : "Create User Account"}
                </h3>
                {usersMessage && (
                  <p
                    style={{
                      color: usersMessage.toLowerCase().includes("success")
                        ? "#16803c"
                        : "#b42318",
                    }}
                  >
                    {usersMessage}
                  </p>
                )}
                <form onSubmit={handleUserSubmit} className="profile-grid">
                  {userRole === "super_admin" && (
                    <div className="profile-field">
                      <label>Establishment *</label>
                      <select
                        required
                        value={userForm.establishment_id}
                        onChange={(e) =>
                          setUserForm({
                            ...userForm,
                            establishment_id: e.target.value,
                            parent_id: "",
                            student_id: "",
                            teacher_id: "",
                          })
                        }
                      >
                        <option value="">Select establishment</option>
                        {establishments.map((est) => (
                          <option key={est.id} value={est.id}>
                            {est.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                  <div className="profile-field">
                    <label>Full Name *</label>
                    <input
                      required
                      minLength="2"
                      maxLength="150"
                      value={userForm.full_name}
                      onChange={(e) =>
                        setUserForm({ ...userForm, full_name: e.target.value })
                      }
                    />
                  </div>
                  <div className="profile-field">
                    <label>Email *</label>
                    <input
                      type="email"
                      required
                      value={userForm.email}
                      onChange={(e) =>
                        setUserForm({ ...userForm, email: e.target.value })
                      }
                    />
                  </div>
                  {!editingUserId && (
                    <div className="profile-field">
                      <label>Initial Password *</label>
                      <div style={{ position: "relative" }}>
                        <input
                          type={showUserPassword ? "text" : "password"}
                          required
                          minLength="8"
                          maxLength="72"
                          autoComplete="new-password"
                          style={{ width: "100%", paddingRight: "44px" }}
                          value={userForm.password}
                          onChange={(e) =>
                            setUserForm({
                              ...userForm,
                              password: e.target.value,
                            })
                          }
                        />
                        <button
                          type="button"
                          onClick={() => setShowUserPassword((v) => !v)}
                          aria-label={
                            showUserPassword ? "Hide password" : "Show password"
                          }
                          title={
                            showUserPassword ? "Hide password" : "Show password"
                          }
                          style={{
                            position: "absolute",
                            right: "8px",
                            top: "50%",
                            transform: "translateY(-50%)",
                            background: "transparent",
                            border: "none",
                            cursor: "pointer",
                            fontSize: "18px",
                            lineHeight: 1,
                            padding: "4px",
                          }}
                        >
                          {showUserPassword ? "🙈" : "👁️"}
                        </button>
                      </div>
                    </div>
                  )}
                  <div className="profile-field">
                    <label>Role *</label>
                    <select
                      value={userForm.role}
                      onChange={(e) =>
                        setUserForm({
                          ...userForm,
                          role: e.target.value,
                          parent_id: "",
                          student_id: "",
                          teacher_id: "",
                        })
                      }
                    >
                      <option value="teacher">Teacher</option>
                      <option value="student">Student</option>
                      <option value="parent">Parent</option>
                      {userRole === "super_admin" && (
                        <option value="admin">Admin</option>
                      )}
                    </select>
                  </div>
                  {userForm.role === "parent" && (
                    <div className="profile-field">
                      <label>Parent Record *</label>
                      <select
                        required
                        disabled={!userForm.establishment_id}
                        value={userForm.parent_id}
                        onChange={(e) =>
                          setUserForm({
                            ...userForm,
                            parent_id: e.target.value,
                          })
                        }
                      >
                        <option value="">
                          {userForm.establishment_id
                            ? "Select parent"
                            : "Select an establishment first"}
                        </option>
                        {parents
                          .filter(
                            (p) =>
                              Number(p.establishment_id) ===
                              Number(userForm.establishment_id)
                          )
                          .map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.full_name}
                            </option>
                          ))}
                      </select>
                    </div>
                  )}
                  {userForm.role === "student" && (
                    <div className="profile-field">
                      <label>Student Record *</label>
                      <select
                        required
                        disabled={!userForm.establishment_id}
                        value={userForm.student_id}
                        onChange={(e) =>
                          setUserForm({
                            ...userForm,
                            student_id: e.target.value,
                          })
                        }
                      >
                        <option value="">
                          {userForm.establishment_id
                            ? "Select student"
                            : "Select an establishment first"}
                        </option>
                        {students
                          .filter(
                            (s) =>
                              Number(s.establishment_id) ===
                              Number(userForm.establishment_id)
                          )
                          .map((s) => (
                            <option key={s.id} value={s.id}>
                              {formatStudentName(s)}
                            </option>
                          ))}
                      </select>
                    </div>
                  )}
                  {userForm.role === "teacher" && (
                    <div className="profile-field">
                      <label>Teacher Record *</label>
                      <select
                        required
                        disabled={!userForm.establishment_id}
                        value={userForm.teacher_id}
                        onChange={(e) =>
                          setUserForm({
                            ...userForm,
                            teacher_id: e.target.value,
                          })
                        }
                      >
                        <option value="">
                          {userForm.establishment_id
                            ? "Select teacher"
                            : "Select an establishment first"}
                        </option>
                        {teachers
                          .filter(
                            (t) =>
                              Number(t.establishment_id) ===
                              Number(userForm.establishment_id)
                          )
                          .map((t) => (
                            <option key={t.id} value={t.id}>
                              {`${t.first_name || ""} ${
                                t.last_name || ""
                              }`.trim()}
                            </option>
                          ))}
                      </select>
                    </div>
                  )}
                  {editingUserId && (
                    <div className="profile-field">
                      <label>Account Status</label>
                      <select
                        value={String(userForm.is_active)}
                        onChange={(e) =>
                          setUserForm({
                            ...userForm,
                            is_active: e.target.value === "true",
                          })
                        }
                      >
                        <option value="true">Active</option>
                        <option value="false">Inactive</option>
                      </select>
                    </div>
                  )}
                  <div
                    style={{
                      display: "flex",
                      gap: "10px",
                      alignItems: "end",
                      flexWrap: "wrap",
                    }}
                  >
                    <button type="submit" className="primary-btn">
                      {editingUserId ? "Save Changes" : "Create Account"}
                    </button>
                    {editingUserId && (
                      <button
                        type="button"
                        className="secondary-button"
                        onClick={() => {
                          setEditingUserId(null);
                          setUserForm({
                            establishment_id: String(
                              currentUser?.establishment_id ?? ""
                            ),
                            full_name: "",
                            email: "",
                            password: "",
                            role: "student",
                            parent_id: "",
                            student_id: "",
                            teacher_id: "",
                            is_active: true,
                          });
                        }}
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                </form>
              </div>

              <div className="content-card">
                <h3>Existing Accounts</h3>
                {usersLoading ? (
                  <p>Loading users...</p>
                ) : (
                  <div style={{ overflowX: "auto" }}>
                    <table className="users-parents-table">
                      <thead>
                        <tr>
                          <th style={{ textAlign: "left", padding: "10px" }}>
                            Name
                          </th>
                          <th style={{ textAlign: "left", padding: "10px" }}>
                            Email
                          </th>
                          <th style={{ textAlign: "left", padding: "10px" }}>
                            Role
                          </th>
                          {userRole === "super_admin" && (
                            <th style={{ textAlign: "left", padding: "10px" }}>
                              Establishment
                            </th>
                          )}
                          <th style={{ textAlign: "left", padding: "10px" }}>
                            Status
                          </th>
                          <th style={{ textAlign: "left", padding: "10px" }}>
                            Actions
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {users.map((u) => (
                          <tr key={u.id}>
                            <td style={{ padding: "10px" }}>{u.full_name}</td>
                            <td style={{ padding: "10px" }}>{u.email}</td>
                            <td style={{ padding: "10px" }}>{u.role}</td>
                            {userRole === "super_admin" && (
                              <td style={{ padding: "10px" }}>
                                {getEstablishmentName(u.establishment_id)}
                              </td>
                            )}
                            <td style={{ padding: "10px" }}>
                              {u.is_active ? "Active" : "Inactive"}
                            </td>
                            <td
                              style={{ padding: "10px", whiteSpace: "nowrap" }}
                            >
                              {u.role !== "super_admin" &&
                                !(userRole === "admin" && u.role === "admin") && (
                                  <button
                                    type="button"
                                    className="secondary-button"
                                    onClick={() => startEditUser(u)}
                                  >
                                    Edit
                                  </button>
                                )}{" "}
                              {u.id !== currentUser?.id &&
                                u.role !== "super_admin" &&
                                !(userRole === "admin" && u.role === "admin") && (
                                  <button
                                    type="button"
                                    className="secondary-button"
                                    onClick={() => handleDeleteUser(u.id)}
                                  >
                                    Delete
                                  </button>
                                )}
                            </td>
                          </tr>
                        ))}
                        {users.length === 0 && (
                          <tr>
                            <td
                              colSpan={userRole === "super_admin" ? 6 : 5}
                              style={{ padding: "14px" }}
                            >
                              No user accounts found.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* PARENTS MODULE */}
          {activeMenu === "Parents" && (
            <div className="module-container">
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">FAMILY MANAGEMENT</p>
                  <h1>Parents</h1>
                  <p className="welcome-description">
                    Manage parent records and link parents to students.
                  </p>
                </div>
              </div>

              <div className="content-card">
                <h3>{editingParentId ? "Edit Parent" : "Add Parent"}</h3>
                {parentsMessage && (
                  <p
                    style={{
                      color: parentsMessage.toLowerCase().includes("success")
                        ? "#16803c"
                        : "#b42318",
                    }}
                  >
                    {parentsMessage}
                  </p>
                )}
                <form onSubmit={handleParentSubmit} className="profile-grid">
                  {userRole === "super_admin" && (
                    <div className="profile-field">
                      <label>Establishment *</label>
                      <select
                        required
                        value={parentForm.establishment_id}
                        onChange={(e) =>
                          setParentForm({
                            ...parentForm,
                            establishment_id: e.target.value,
                          })
                        }
                      >
                        <option value="">Select establishment</option>
                        {establishments.map((est) => (
                          <option key={est.id} value={est.id}>
                            {est.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                  <div className="profile-field">
                    <label>Full Name *</label>
                    <input
                      required
                      minLength="2"
                      maxLength="150"
                      value={parentForm.full_name}
                      onChange={(e) =>
                        setParentForm({
                          ...parentForm,
                          full_name: e.target.value,
                        })
                      }
                    />
                  </div>
                  <div className="profile-field">
                    <label>Phone</label>
                    <input
                      type="tel"
                      maxLength="30"
                      value={parentForm.phone}
                      onChange={(e) =>
                        setParentForm({ ...parentForm, phone: e.target.value })
                      }
                    />
                  </div>
                  <div className="profile-field">
                    <label>Email</label>
                    <input
                      type="email"
                      maxLength="150"
                      value={parentForm.email}
                      onChange={(e) =>
                        setParentForm({ ...parentForm, email: e.target.value })
                      }
                    />
                  </div>
                  <div
                    style={{ display: "flex", gap: "10px", alignItems: "end" }}
                  >
                    <button type="submit" className="primary-btn">
                      {editingParentId ? "Save Changes" : "Add Parent"}
                    </button>
                    {editingParentId && (
                      <button
                        type="button"
                        className="secondary-button"
                        onClick={() => {
                          setEditingParentId(null);
                          setParentForm({
                            establishment_id: String(
                              currentUser?.establishment_id ?? ""
                            ),
                            full_name: "",
                            phone: "",
                            email: "",
                          });
                        }}
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                </form>
              </div>

              <div className="content-card">
                <h3>Link Parent to Student</h3>
                <form
                  onSubmit={handleParentStudentLink}
                  className="profile-grid"
                >
                  <div className="profile-field">
                    <label>Parent *</label>
                    <select
                      required
                      value={parentLinkForm.parent_id}
                      onChange={(e) =>
                        setParentLinkForm({
                          ...parentLinkForm,
                          parent_id: e.target.value,
                          student_id: "",
                        })
                      }
                    >
                      <option value="">Select parent</option>
                      {parents.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.full_name}
                          {userRole === "super_admin"
                            ? ` (${getEstablishmentName(p.establishment_id)})`
                            : ""}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="profile-field">
                    <label>Student *</label>
                    <select
                      required
                      value={parentLinkForm.student_id}
                      onChange={(e) =>
                        setParentLinkForm({
                          ...parentLinkForm,
                          student_id: e.target.value,
                        })
                      }
                    >
                      <option value="">Select student</option>
                      {students
                        .filter((s) => {
                          const selectedParent = parents.find(
                            (p) =>
                              Number(p.id) === Number(parentLinkForm.parent_id)
                          );
                          return selectedParent
                            ? Number(s.establishment_id) ===
                                Number(selectedParent.establishment_id)
                            : Number(s.establishment_id) ===
                                Number(currentUser?.establishment_id);
                        })
                        .map((s) => (
                          <option key={s.id} value={s.id}>
                            {formatStudentName(s)}
                          </option>
                        ))}
                    </select>
                  </div>
                  <div style={{ display: "flex", alignItems: "end" }}>
                    <button type="submit" className="primary-btn">
                      Link Parent & Student
                    </button>
                  </div>
                </form>
                <p
                  style={{ color: "#777", fontSize: "13px", marginTop: "10px" }}
                >
                  The backend checks that the parent and student belong to the
                  same school and prevents duplicate links.
                </p>
              </div>

              <div className="content-card">
                <h3>Parents List</h3>
                {parentsLoading ? (
                  <p>Loading parents...</p>
                ) : (
                  <div style={{ overflowX: "auto" }}>
                    <table className="users-parents-table">
                      <thead>
                        <tr>
                          <th style={{ textAlign: "left", padding: "10px" }}>
                            Name
                          </th>
                          <th style={{ textAlign: "left", padding: "10px" }}>
                            Email
                          </th>
                          <th style={{ textAlign: "left", padding: "10px" }}>
                            Phone
                          </th>
                          <th style={{ textAlign: "left", padding: "10px" }}>
                            Establishment
                          </th>
                          <th style={{ textAlign: "left", padding: "10px" }}>
                            Actions
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {parents.map((parent) => (
                          <tr key={parent.id}>
                            <td style={{ padding: "10px" }}>
                              {parent.full_name}
                            </td>
                            <td style={{ padding: "10px" }}>
                              {parent.email || "—"}
                            </td>
                            <td style={{ padding: "10px" }}>
                              {parent.phone || "—"}
                            </td>
                            <td style={{ padding: "10px" }}>
                              {getEstablishmentName(parent.establishment_id)}
                            </td>
                            <td
                              style={{ padding: "10px", whiteSpace: "nowrap" }}
                            >
                              <button
                                type="button"
                                className="secondary-button"
                                onClick={() => startEditParent(parent)}
                              >
                                Edit
                              </button>{" "}
                              <button
                                type="button"
                                className="secondary-button"
                                onClick={() => handleDeleteParent(parent.id)}
                              >
                                Delete
                              </button>
                            </td>
                          </tr>
                        ))}
                        {parents.length === 0 && (
                          <tr>
                            <td colSpan="5" style={{ padding: "14px" }}>
                              No parents found.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* MY PROFILE */}
          {activeMenu === "My Profile" && (
            <div className="module-container">
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACCOUNT MANAGEMENT</p>
                  <h1>My Profile</h1>
                  <p className="welcome-description">
                    View your personal account information.
                  </p>
                </div>
              </div>

              <div className="content-card">
                <h3>Personal Information</h3>

                {currentUser ? (
                  <div className="profile-grid">
                    <div className="profile-field">
                      <label>Full Name</label>
                      <input type="text" value={currentUser.full_name} readOnly />
                    </div>

                    <div className="profile-field">
                      <label>Email Address</label>
                      <input type="email" value={currentUser.email} readOnly />
                    </div>

                    <div className="profile-field">
                      <label>Role</label>
                      <input type="text" value={currentUser.role} readOnly />
                    </div>

                    <div className="profile-field">
                      <label>Establishment</label>
                      <input
                        type="text"
                        value={
                          currentUser.role === "super_admin"
                            ? "All Establishments (Super Admin)"
                            : getEstablishmentName(currentUser.establishment_id)
                        }
                        readOnly
                      />
                    </div>

                    <div className="profile-field">
                      <label>Account Status</label>
                      <input
                        type="text"
                        value={currentUser.is_active ? "Active" : "Inactive"}
                        readOnly
                      />
                    </div>
                  </div>
                ) : (
                  <p>Loading profile information...</p>
                )}
              </div>
            </div>
          )}

          {/* SETTINGS */}
          {activeMenu === "Settings" && (
            <div className="module-container settings-module">
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">SYSTEM PREFERENCES</p>
                  <h1>Settings</h1>
                  <p className="welcome-description">
                    Customize your NEXORA experience.
                  </p>
                </div>
              </div>

              <div className="content-card settings-card">
                <h3>Notifications</h3>
                <p>Manage how you receive notifications.</p>

                <div className="setting-option">
                  <div>
                    <strong>Email Notifications</strong>
                    <p>Receive important updates by email.</p>
                  </div>

                  <input
                    type="checkbox"
                    checked={settings.emailNotifications}
                    onChange={(e) =>
                      updateSetting("emailNotifications", e.target.checked)
                    }
                  />
                </div>

                <div className="setting-option">
                  <div>
                    <strong>System Notifications</strong>
                    <p>Receive notifications inside NEXORA.</p>
                  </div>

                  <input
                    type="checkbox"
                    checked={settings.systemNotifications}
                    onChange={(e) =>
                      updateSetting("systemNotifications", e.target.checked)
                    }
                  />
                </div>
              </div>

              <div className="content-card settings-card">
                <h3>Account Information</h3>

                {currentUser ? (
                  <div className="settings-account-info">
                    <p>
                      <strong>Name:</strong> {currentUser.full_name}
                    </p>
                    <p>
                      <strong>Email:</strong> {currentUser.email}
                    </p>
                    <p>
                      <strong>Role:</strong> {currentUser.role}
                    </p>
                  </div>
                ) : (
                  <p>Loading account information...</p>
                )}
              </div>
            </div>
          )}

          {/* SCHOOL REGISTRATION REQUESTS */}
          {activeMenu === "Demandes d'inscription" && (
            <section className="panel" style={{ padding: "25px" }}>
              <div className="panel-header">
                <div>
                  <h3>School Registration Requests</h3>
                  <p>Review and manage new school registration applications.</p>
                </div>

                <button
                  className="primary-btn"
                  onClick={fetchRegistrationRequests}
                >
                  Refresh
                </button>
              </div>

              {requestError && (
                <p style={{ color: "#b42318", marginTop: "15px" }}>
                  {requestError}
                </p>
              )}

              {requestsLoading ? (
                <p style={{ padding: "25px", color: "#888" }}>
                  Loading registration requests...
                </p>
              ) : registrationRequests.length === 0 ? (
                <p style={{ padding: "25px", color: "#888" }}>
                  No registration requests found.
                </p>
              ) : (
                <div style={{ overflowX: "auto", marginTop: "20px" }}>
                  <table style={{ width: "100%", borderCollapse: "collapse" }}>
                    <thead>
                      <tr style={{ textAlign: "left", background: "#fff5eb" }}>
                        <th style={{ padding: "13px" }}>School</th>
                        <th style={{ padding: "13px" }}>
                          Responsible Person
                        </th>
                        <th style={{ padding: "13px" }}>Email</th>
                        <th style={{ padding: "13px" }}>Phone</th>
                        <th style={{ padding: "13px" }}>Status</th>
                        <th style={{ padding: "13px" }}>Actions</th>
                      </tr>
                    </thead>

                    <tbody>
                      {registrationRequests.map((request) => (
                        <tr
                          key={request.id}
                          style={{ borderBottom: "1px solid #eee" }}
                        >
                          <td style={{ padding: "13px" }}>
                            <strong>{request.establishment_name}</strong>
                            {request.address && (
                              <p style={{ fontSize: "12px", color: "#888" }}>
                                {request.address}
                              </p>
                            )}
                          </td>

                          <td style={{ padding: "13px" }}>
                            {request.responsible_full_name}
                          </td>

                          <td style={{ padding: "13px" }}>{request.email}</td>

                          <td style={{ padding: "13px" }}>{request.phone}</td>

                          <td style={{ padding: "13px" }}>
                            <span
                              style={{
                                padding: "6px 10px",
                                borderRadius: "20px",
                                fontSize: "12px",
                                fontWeight: "600",
                                background:
                                  request.status === "accepted"
                                    ? "#e8f5e9"
                                    : request.status === "rejected"
                                    ? "#fdecea"
                                    : "#fff2e0",
                                color:
                                  request.status === "accepted"
                                    ? "#287d46"
                                    : request.status === "rejected"
                                    ? "#b42318"
                                    : "#c96825",
                              }}
                            >
                              {REQUEST_STATUS_LABELS[request.status] ||
                                request.status}
                            </span>
                          </td>

                          <td style={{ padding: "13px" }}>
                            {request.status === "pending" ? (
                              <div
                                style={{
                                  display: "flex",
                                  gap: "8px",
                                  flexWrap: "wrap",
                                }}
                              >
                                <button
                                  className="primary-btn"
                                  onClick={() =>
                                    handleAcceptRegistration(request.id)
                                  }
                                >
                                  Accept
                                </button>

                                <button
                                  onClick={() => {
                                    setSelectedRequestId(request.id);
                                    setRejectionReason("");
                                  }}
                                  style={{
                                    padding: "9px 13px",
                                    border: "1px solid #e4772e",
                                    color: "#c96825",
                                    background: "#fff",
                                    borderRadius: "8px",
                                    cursor: "pointer",
                                  }}
                                >
                                  Reject
                                </button>
                              </div>
                            ) : (
                              <div
                                style={{
                                  display: "flex",
                                  gap: "8px",
                                  alignItems: "center",
                                  flexWrap: "wrap",
                                }}
                              >
                                <span
                                  style={{ color: "#888", fontSize: "12px" }}
                                >
                                  Reviewed
                                </span>

                                {request.status === "accepted" && (
                                  <button
                                    onClick={() =>
                                      handleResendActivation(request.id)
                                    }
                                    style={{
                                      padding: "6px 10px",
                                      border: "1px solid #e4772e",
                                      color: "#c96825",
                                      background: "#fff",
                                      borderRadius: "8px",
                                      cursor: "pointer",
                                      fontSize: "12px",
                                    }}
                                  >
                                    Resend activation email
                                  </button>
                                )}
                              </div>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {selectedRequestId !== null && (
                <div
                  style={{
                    marginTop: "25px",
                    padding: "20px",
                    background: "#fff8f2",
                    border: "1px solid #f2d5bd",
                    borderRadius: "12px",
                  }}
                >
                  <h3>Reject Registration Request</h3>

                  <p style={{ color: "#777", fontSize: "13px" }}>
                    You can provide an optional reason for rejecting this
                    request.
                  </p>

                  <textarea
                    value={rejectionReason}
                    onChange={(e) => setRejectionReason(e.target.value)}
                    placeholder="Rejection reason (optional)"
                    maxLength={1000}
                    rows={3}
                    style={{ width: "100%", margin: "12px 0" }}
                  />

                  <div style={{ display: "flex", gap: "10px" }}>
                    <button
                      className="primary-btn"
                      onClick={handleRejectRegistration}
                    >
                      Confirm Rejection
                    </button>

                    <button
                      onClick={() => {
                        setSelectedRequestId(null);
                        setRejectionReason("");
                      }}
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}
            </section>
          )}

          {/* OTHER MODULES */}
          {activeMenu !== "Dashboard" &&
            activeMenu !== "Demandes d'inscription" &&
            activeMenu !== "Users" &&
            activeMenu !== "Parents" &&
            activeMenu !== "Students" &&
            activeMenu !== "Teachers" &&
            activeMenu !== "Classes" &&
            activeMenu !== "Subjects" &&
            activeMenu !== "Grades" &&
            activeMenu !== "Attendance" &&
            activeMenu !== "Schedules" &&
            activeMenu !== "Homeworks" &&
            activeMenu !== "Assessments" &&
            activeMenu !== "Calendar" &&
            activeMenu !== "Fees & Payments" &&
            activeMenu !== "My Profile" &&
            activeMenu !== "Settings" && (
              <div className="welcome-section">
                <div>
                  <p className="welcome-label">ACADEMIC MANAGEMENT SYSTEM</p>
                  <h1>{activeMenu}</h1>
                  <p className="welcome-description">
                    This module will be implemented soon.
                  </p>
                </div>
              </div>
            )}
        </div>
      </main>
    </div>
  );
}

export default App;