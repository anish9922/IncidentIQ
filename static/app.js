// ============================================================
// INCIDENTIQ - COMPLETE FRONTEND JAVASCRIPT
// ============================================================

// ================= GLOBAL VARIABLES =================

const $ = (id) => document.getElementById(id);

let user = null;
let page = 1;
let view = "dashboard";
let register = false;
let engineers = [];

// Prevent HTML injection when displaying database values
const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[c]);


// ================= API CONNECTION =================

async function api(url, method = "GET", data) {

    const res = await fetch(url, {
        method: method,
        headers: {
            "Content-Type": "application/json"
        },
        body: data === undefined ? undefined : JSON.stringify(data)
    });

    const json = await res.json().catch(() => ({
        error: "Invalid server response"
    }));

    if (!res.ok) {
        throw new Error(json.error || "Request failed");
    }

    return json;
}


// ================= NOTIFICATIONS =================

function notice(message, error = false) {

    $("notice").textContent = message;

    $("notice").className = error ? "warning" : "";
}


// ================= LOGIN / REGISTRATION =================

function authMode(mode) {

    register = mode;

    $("nameWrap").hidden = !mode;
    $("roleWrap").hidden = !mode;

    $("authSubmit").textContent =
        mode ? "Create account" : "Login";
}


$("authForm").onsubmit = async (e) => {

    e.preventDefault();

    try {

        const data = {
            email: $("authEmail").value,
            password: $("authPassword").value
        };

        if (register) {

            data.name = $("authName").value;
            data.role = $("authRole").value;

            await api("/api/register", "POST", data);

            alert("Account created successfully. Please log in.");

            authMode(false);

        } else {

            const response = await api(
                "/api/login",
                "POST",
                data
            );

            user = response.user;

            start();
        }

    } catch (error) {

        alert(error.message);
    }
};


// ================= LOGOUT =================

$("logout").onclick = async () => {

    try {

        await api("/api/logout", "POST");

        location.reload();

    } catch (error) {

        notice(error.message, true);
    }
};


// ================= SIDEBAR NAVIGATION =================

document.querySelectorAll("[data-view]").forEach((button) => {

    button.addEventListener("click", () => {

        show(button.dataset.view);

    });

});


// ================= START APPLICATION =================

function start() {

    $("auth").hidden = true;

    $("app").hidden = false;

    $("identity").textContent =
        `${user.name} · ${user.role}`;

    // Enable floating chatbot after login
    document.body.classList.add("chatbot-enabled");

    // Show User Management only to Admin
    const userManagementButton = $("userManagementButton");

    if (userManagementButton) {

        userManagementButton.hidden =
            user.role !== "admin";
    }

    show("dashboard");
}


// ================= PAGE NAVIGATION =================

async function show(name) {

    // Restrict User Management to Admin
    if (name === "users" && user.role !== "admin") {

        notice("Admin access required", true);

        return;
    }

    view = name;

    page = 1;

    document.querySelectorAll("[data-view]").forEach((button) => {

        button.classList.toggle(
            "active",
            button.dataset.view === name
        );

    });

    const headings = {
        dashboard: "Dashboard",
        incidents: "Incident Management",
        monitor: "Application Monitoring",
        sla: "SLA Management",
        guide: "Troubleshooting Guidelines",
        chat: "Support Chatbot",
        settings: "Profile & Settings",
        users: "User Management"
    };

    $("heading").textContent =
        headings[name] || "IncidentIQ";

    $("breadcrumb").textContent =
        name.toUpperCase();

    notice("");

    const pages = {
        dashboard: dashboard,
        incidents: incidents,
        monitor: monitor,
        sla: sla,
        guide: guide,
        chat: chat,
        settings: settings,
        users: userManagement
    };

    try {

        if (!pages[name]) {
            throw new Error("Page not found");
        }

        await pages[name]();

    } catch (error) {

        notice(error.message, true);
    }
}


// ================= DASHBOARD CARDS =================

function card(label, value, extra = "") {

    return `
        <div class="card metric">
            <small>${esc(label)}</small>
            <strong>${esc(value)}</strong>
            <small>${esc(extra)}</small>
        </div>
    `;
}


// ================= DASHBOARD GRAPHS =================

function bars(obj) {

    const max = Math.max(
        1,
        ...Object.values(obj)
    );

    return Object.entries(obj).map(([key, value]) => {

        return `
            <div class="barrow">

                <span>${esc(key)}</span>

                <div class="track">
                    <div class="fill"
                         style="width:${100 * value / max}%">
                    </div>
                </div>

                <b>${value}</b>

            </div>
        `;

    }).join("");
}


// ================= DASHBOARD =================

async function dashboard() {

    const [data, monitoring] = await Promise.all([
        api("/api/dashboard"),
        api("/api/monitoring")
    ]);

    const unresolved =
        data.statuses.Open +
        data.statuses["In Progress"];

    $("content").innerHTML = `

        <div class="grid">

            ${card(
                "TOTAL TICKETS",
                data.total,
                "All incidents"
            )}

            ${card(
                "OPEN",
                data.statuses.Open,
                "Awaiting action"
            )}

            ${card(
                "UNRESOLVED",
                unresolved,
                "Open + In Progress"
            )}

            ${card(
                "SLA PRIORITY P1",
                data.unresolved.P1,
                "Unresolved critical"
            )}

        </div>

        <div class="grid">

            ${card(
                "CPU UTILIZATION",
                monitoring.cpu_percent + "%",
                "Local machine"
            )}

            ${card(
                "MEMORY UTILIZATION",
                monitoring.memory_percent + "%",
                "Local machine"
            )}

            ${card(
                "RESPONSE TIME",
                monitoring.response_time_ms + " ms",
                "Database query"
            )}

            ${card(
                "APPLICATION HEALTH",
                monitoring.health,
                "Current snapshot"
            )}

        </div>

        <div class="two">

            <div class="card">

                <h3>Incidents by Status</h3>

                ${bars(data.statuses)}

            </div>

            <div class="card">

                <h3>Unresolved by Priority</h3>

                ${bars(data.unresolved)}

            </div>

        </div>

        <p class="hint">
            Monitoring values reflect the machine running Flask,
            not remote application servers.
        </p>
    `;
}


// ================= INCIDENT MANAGEMENT =================

async function incidents() {

    engineers = (
        await api("/api/engineers")
    ).engineers;

    $("content").innerHTML = `

        <div class="panel">

            <h3>Create Incident</h3>

            <form id="newTicket">

                <div class="two">

                    <label>
                        Title
                        <input
                            name="title"
                            required
                            minlength="3"
                            maxlength="120"
                        >
                    </label>

                    <label>
                        Application
                        <input
                            name="application"
                            required
                            minlength="2"
                            maxlength="80"
                        >
                    </label>

                </div>

                <label>
                    Description
                    <textarea
                        name="description"
                        required
                        minlength="5"
                        maxlength="2000"
                    ></textarea>
                </label>

                <label>
                    Priority

                    <select name="priority">
                        <option>P1</option>
                        <option>P2</option>
                        <option>P3</option>
                    </select>

                </label>

                <button class="primary">
                    Create Ticket
                </button>

            </form>

        </div>

        <br>

        <div class="panel">

            <div class="toolbar">

                <h3>Incident Queue</h3>

                <select id="filterStatus">
                    <option value="">All statuses</option>
                    <option>Open</option>
                    <option>In Progress</option>
                    <option>Resolved</option>
                    <option>Closed</option>
                </select>

                <select id="filterPriority">
                    <option value="">All priorities</option>
                    <option>P1</option>
                    <option>P2</option>
                    <option>P3</option>
                </select>

            </div>

            <div id="ticketList"></div>

        </div>
    `;

    $("newTicket").onsubmit = async (e) => {

        e.preventDefault();

        try {

            const data = Object.fromEntries(
                new FormData(e.target)
            );

            await api(
                "/api/incidents",
                "POST",
                data
            );

            e.target.reset();

            notice("Ticket created successfully");

            page = 1;

            await loadTickets();

        } catch (error) {

            notice(error.message, true);
        }
    };

    ["filterStatus", "filterPriority"].forEach((id) => {

        $(id).onchange = () => {

            page = 1;

            loadTickets();
        };
    });

    await loadTickets();
}


// ================= LOAD INCIDENTS =================

async function loadTickets() {

    try {

        const status = encodeURIComponent(
            $("filterStatus").value
        );

        const priority = encodeURIComponent(
            $("filterPriority").value
        );

        const data = await api(
            `/api/incidents?page=${page}&size=8&status=${status}&priority=${priority}`
        );

        const rows = data.items.map((ticket) => {

            const statusOptions = [
                "Open",
                "In Progress",
                "Resolved",
                "Closed"
            ].map((status) => {

                return `
                    <option
                        ${ticket.status === status ? "selected" : ""}
                    >
                        ${status}
                    </option>
                `;

            }).join("");

            let assignment = esc(
                ticket.assignee || "Unassigned"
            );

            if (user.role === "admin") {

                const engineerOptions = engineers.map((engineer) => {

                    return `
                        <option
                            value="${engineer.id}"
                            ${ticket.assigned_to === engineer.id
                                ? "selected"
                                : ""}
                        >
                            ${esc(engineer.name)}
                        </option>
                    `;

                }).join("");

                assignment = `
                    <select data-assign="${ticket.id}">

                        <option value="">
                            Unassigned
                        </option>

                        ${engineerOptions}

                    </select>
                `;
            }

            return `
                <tr>

                    <td>#${ticket.id}</td>

                    <td>
                        <b>${esc(ticket.title)}</b>
                        <br>
                        <small>${esc(ticket.application)}</small>
                    </td>

                    <td>
                        <span class="badge ${ticket.priority}">
                            ${ticket.priority}
                        </span>
                    </td>

                    <td>
                        <select data-status="${ticket.id}">
                            ${statusOptions}
                        </select>
                    </td>

                    <td>${assignment}</td>

                    <td class="${ticket.breached ? "red" : "green"}">

                        ${ticket.breached
                            ? "Breached"
                            : ticket.remaining_minutes + " min left"}

                    </td>

                </tr>
            `;

        }).join("");

        $("ticketList").innerHTML = `

            <div class="tablewrap">

                <table>

                    <thead>
                        <tr>
                            <th>ID</th>
                            <th>Title / Application</th>
                            <th>Priority</th>
                            <th>Status</th>
                            <th>Assigned To</th>
                            <th>SLA</th>
                        </tr>
                    </thead>

                    <tbody>
                        ${rows}
                    </tbody>

                </table>

            </div>

            <div class="pager">

                <span>
                    Page ${page} · ${data.total} tickets
                </span>

                <button
                    class="secondary"
                    id="prev"
                    ${page <= 1 ? "disabled" : ""}
                >
                    Previous
                </button>

                <button
                    class="secondary"
                    id="next"
                    ${page * 8 >= data.total ? "disabled" : ""}
                >
                    Next
                </button>

            </div>
        `;

        $("prev").onclick = () => {

            page--;

            loadTickets();
        };

        $("next").onclick = () => {

            page++;

            loadTickets();
        };

        document.querySelectorAll("[data-status]").forEach((el) => {

            el.onchange = () => {

                updateTicket(
                    el.dataset.status,
                    { status: el.value }
                );
            };
        });

        document.querySelectorAll("[data-assign]").forEach((el) => {

            el.onchange = () => {

                updateTicket(
                    el.dataset.assign,
                    {
                        assigned_to: el.value
                            ? Number(el.value)
                            : null
                    }
                );
            };
        });

    } catch (error) {

        notice(error.message, true);
    }
}


// ================= UPDATE INCIDENT =================

async function updateTicket(id, data) {

    try {

        await api(
            "/api/incidents/" + id,
            "PATCH",
            data
        );

        notice("Ticket updated successfully");

    } catch (error) {

        notice(error.message, true);

    } finally {

        await loadTickets();
    }
}


// ================= APPLICATION MONITORING =================

async function monitor() {

    try {

        const m = await api("/api/monitoring");

        const databaseTime =
            m.response_time_ms === null
                ? "Unavailable"
                : m.response_time_ms + " ms";

        $("content").innerHTML = `

            <div class="grid">

                ${card(
                    "CPU UTILIZATION",
                    m.cpu_percent + "%",
                    "System CPU"
                )}

                ${card(
                    "MEMORY UTILIZATION",
                    m.memory_percent + "%",
                    "System RAM"
                )}

                ${card(
                    "POSTGRESQL RESPONSE",
                    databaseTime,
                    "Database query latency"
                )}

                ${card(
                    "SYSTEM HEALTH",
                    m.health,
                    "Current status"
                )}

            </div>

            <div class="panel">

                <h3>Application Monitoring</h3>

                <div class="grid">

                    ${card(
                        "DATABASE",
                        "PostgreSQL",
                        "Database engine"
                    )}

                    ${card(
                        "CONNECTION",
                        m.database_status,
                        "Database availability"
                    )}

                </div>

                <h3>System Resource Utilization</h3>

                ${bars({
                    CPU: m.cpu_percent,
                    Memory: m.memory_percent
                })}

                <p class="hint">
                    ${esc(m.source)}
                </p>

                <button
                    class="primary"
                    id="refresh"
                    type="button"
                >
                    Refresh Metrics
                </button>

            </div>
        `;

        $("refresh").onclick = monitor;

    } catch (error) {

        notice(
            "Monitoring failed: " + error.message,
            true
        );

    }

}


// ================= SLA MANAGEMENT =================

async function sla() {

    const data = await api(
        "/api/incidents?size=50"
    );

    const breached = data.items.filter(
        (ticket) => ticket.breached
    ).length;

    $("content").innerHTML = `

        <div class="grid">

            ${card("P1 SLA", "4 hours")}

            ${card("P2 SLA", "8 hours")}

            ${card("P3 SLA", "24 hours")}

            ${card(
                "BREACHED (VISIBLE PAGE)",
                breached
            )}

        </div>

        <div class="panel">

            <h3>Priority & Deadline Policy</h3>

            <p>
                Sample SLA thresholds for training.
                A breached incident exceeds its deadline.
            </p>

            <p class="hint">
                This page summarizes up to 50 recent tickets.
            </p>

        </div>
    `;
}


// ================= TROUBLESHOOTING GUIDELINES =================

function guide() {

    const guidelines = [

        [
            "High CPU",
            "Check top processes, load averages, deployment changes, and request volume."
        ],

        [
            "Memory Pressure",
            "Inspect RSS, heap dumps, memory leaks, and garbage collection."
        ],

        [
            "Database Connectivity",
            "Check connection pool, network, credentials, slow queries, and DB status."
        ],

        [
            "High Latency",
            "Compare response time baselines, downstream dependencies, and traces."
        ],

        [
            "P1 Outage",
            "Confirm impact, assign an incident commander, escalate, communicate, and document recovery."
        ],

        [
            "SLA Breach",
            "Check ownership, priority, elapsed time, and escalation policy."
        ]

    ];

    $("content").innerHTML = `

        <div class="panel">

            <h3>Production Troubleshooting Runbooks</h3>

            ${guidelines.map(([title, description]) => `

                <div class="guideitem">

                    <b>${esc(title)}</b>

                    <p>${esc(description)}</p>

                </div>

            `).join("")}

        </div>
    `;
}


// ================= MAIN CHATBOT PAGE =================

function chat() {

    $("content").innerHTML = `

        <div class="panel">

            <h3>✦ IncidentIQ Assistant</h3>

            <p class="hint">
                Ask about production incidents,
                application issues, or troubleshooting.
            </p>

            <div
                class="chatlog"
                id="chatlog"
                aria-live="polite"
            >

                <div class="bubble bot">
                    Hello! How can I help with your incidents?
                </div>

            </div>

            <form class="chatentry" id="chatForm">

                <input
                    id="chatInput"
                    placeholder="Ask your question..."
                    required
                    maxlength="1000"
                    aria-label="Message"
                >

                <button class="primary">
                    Send
                </button>

            </form>

        </div>
    `;

    $("chatForm").onsubmit = async (e) => {

        e.preventDefault();

        const message = $("chatInput").value.trim();

        if (!message) return;

        addBubble(message, "mine");

        $("chatInput").value = "";

        try {

            const response = await api(
                "/api/chat",
                "POST",
                { message }
            );

            addBubble(
                response.reply || "No response available.",
                "bot"
            );

        } catch (error) {

            addBubble(error.message, "bot");
        }
    };
}


// ================= CHAT MESSAGE DISPLAY =================

function addBubble(text, type) {

    const element = document.createElement("div");

    element.className = "bubble " + type;

    element.textContent = text;

    $("chatlog").appendChild(element);

    $("chatlog").scrollTop =
        $("chatlog").scrollHeight;
}


// ================= PROFILE SETTINGS =================

function settings() {

    $("content").innerHTML = `

        <div class="two">

            <div class="panel">

                <h3>My Profile</h3>

                <form id="profile">

                    <label>
                        Name

                        <input
                            name="name"
                            value="${esc(user.name)}"
                            required
                            minlength="2"
                            maxlength="80"
                        >

                    </label>

                    <p>
                        Email: ${esc(user.email)}
                        <br>
                        Role: ${esc(user.role)}
                    </p>

                    <button class="primary">
                        Save Profile
                    </button>

                </form>

            </div>

            <div class="panel">

                <h3>Change Password</h3>

                <form id="password">

                    <label>
                        Current Password

                        <input
                            name="old_password"
                            type="password"
                            required
                        >
                    </label>

                    <label>
                        New Password

                        <input
                            name="new_password"
                            type="password"
                            required
                            minlength="8"
                        >
                    </label>

                    <button class="primary">
                        Update Password
                    </button>

                </form>

            </div>

        </div>
    `;

    $("profile").onsubmit = async (e) => {

        e.preventDefault();

        try {

            const data = Object.fromEntries(
                new FormData(e.target)
            );

            await api(
                "/api/me",
                "PATCH",
                data
            );

            user.name = data.name;

            $("identity").textContent =
                `${user.name} · ${user.role}`;

            notice("Profile updated");

        } catch (error) {

            notice(error.message, true);
        }
    };

    $("password").onsubmit = async (e) => {

        e.preventDefault();

        try {

            const data = Object.fromEntries(
                new FormData(e.target)
            );

            await api(
                "/api/me/password",
                "POST",
                data
            );

            e.target.reset();

            notice("Password changed");

        } catch (error) {

            notice(error.message, true);
        }
    };
}


// ============================================================
// ADMIN USER MANAGEMENT
// ============================================================

async function userManagement() {
  
    // Only Admin can access this page
    if (!user || user.role !== "admin") {

        notice("Admin access required", true);

        return;
    }

    // Fetch users from PostgreSQL through Flask
    const response = await api("/api/admin/users");

    const users = response.users;

    const totalAdmins = users.filter(
        (account) => account.role === "admin"
    ).length;

    const totalEngineers = users.filter(
        (account) => account.role === "engineer"
    ).length;

    $("content").innerHTML = `

        <div class="grid">

            ${card(
                "TOTAL USERS",
                users.length,
                "Registered accounts"
            )}

            ${card(
                "ADMINS",
                totalAdmins,
                "Administrator accounts"
            )}

            ${card(
                "ENGINEERS",
                totalEngineers,
                "Engineer accounts"
            )}

        </div>

        <div class="panel">

            <h3>Create New Admin</h3>

            <form id="createAdminForm">

                <label>
                    Full Name
                    <input
                        name="name"
                        required
                        minlength="2"
                        maxlength="80"
                        autocomplete="name"
                    >
                </label>

                <label>
                    Email
                    <input
                        name="email"
                        type="email"
                        required
                        autocomplete="email"
                    >
                </label>

                <label>
                    Password
                    <input
                        name="password"
                        type="password"
                        minlength="8"
                        maxlength="128"
                        required
                        autocomplete="new-password"
                    >
                </label>

                <button class="primary" type="submit">
                    Create Admin Account
                </button>

            </form>

        </div>

        <div class="panel">

            <h3>👥 User Management</h3>

            <p class="hint">
                View registered Engineers and Admins.
                Admins can promote Engineers.
            </p>

            <div class="tablewrap">

                <table>

                    <thead>

                        <tr>
                            <th>User ID</th>
                            <th>Name</th>
                            <th>Email</th>
                            <th>Role</th>
                            <th>Action</th>
                        </tr>

                    </thead>

                    <tbody id="usersTableBody"></tbody>

                </table>

            </div>

        </div>
    `;

    document.getElementById("createAdminForm").onsubmit = async (e) => {

        e.preventDefault();

        const data = Object.fromEntries(
            new FormData(e.target)
        );

        try {

            await api(
                "/api/admin/create-admin",
                "POST",
                data
            );

            alert("New Admin account created successfully!");

            await userManagement();

        } catch (error) {

            alert(error.message);
        }
    };

    const tbody = $("usersTableBody");

    // Display all users
    users.forEach((account) => {

        const row = document.createElement("tr");

        const values = [
            account.id,
            account.name,
            account.email,
            account.role
        ];

        // Create table cells safely
        values.forEach((value) => {

            const cell = document.createElement("td");

            cell.textContent = value;

            row.appendChild(cell);
        });

        const actionCell = document.createElement("td");

        // Engineers can be promoted
        if (account.role === "engineer") {

            const button = document.createElement("button");

            button.type = "button";

            button.className = "primary";

            button.textContent = "Promote to Admin";

            button.addEventListener("click", async () => {

                const confirmed = confirm(
                    `Are you sure you want to promote ${account.name} to Admin?`
                );

                if (!confirmed) return;

                button.disabled = true;

                try {

                    await api(
                        `/api/admin/users/${account.id}/role`,
                        "PATCH",
                        {
                            role: "admin"
                        }
                    );

                    alert(
                        `${account.name} has been promoted to Admin successfully.`
                    );

                    await userManagement();

                } catch (error) {

                    notice(error.message, true);

                    button.disabled = false;
                }
            });

            actionCell.appendChild(button);

        } else {

            actionCell.textContent = "Administrator";
        }

        row.appendChild(actionCell);

        tbody.appendChild(row);
    });
}


// ============================================================
// FLOATING CHATBOT
// ============================================================

const chatbotToggle = $("chatbotToggle");
const chatbotWindow = $("chatbotWindow");
const chatbotClose = $("chatbotClose");

const floatingChatForm = $("floatingChatForm");
const floatingChatInput = $("floatingChatInput");
const floatingChatMessages = $("floatingChatMessages");

const chatbotPagination = $("chatbotPagination");

const chatPrev = $("chatPrev");
const chatNext = $("chatNext");
const chatPageInfo = $("chatPageInfo");

let currentChatQuestion = "";
let currentChatPage = 1;


// ================= OPEN AND CLOSE CHATBOT =================

if (chatbotToggle && chatbotWindow && chatbotClose) {

    chatbotToggle.addEventListener("click", function () {

        chatbotWindow.hidden = !chatbotWindow.hidden;

        chatbotToggle.setAttribute(
            "aria-expanded",
            String(!chatbotWindow.hidden)
        );

        if (!chatbotWindow.hidden) {
            floatingChatInput.focus();
        }

    });

    chatbotClose.addEventListener("click", function () {

        chatbotWindow.hidden = true;

        chatbotToggle.setAttribute("aria-expanded", "false");

    });
}


// ================= DISPLAY FLOATING CHAT MESSAGE =================

function displayFloatingMessage(message, sender) {

    if (!floatingChatMessages) return;

    const messageDiv = document.createElement("div");

    messageDiv.className =
        "chatbot-message " +
        (sender === "user" ? "user-message" : "bot-message");

    messageDiv.textContent = message;

    floatingChatMessages.appendChild(messageDiv);

    floatingChatMessages.scrollTop =
        floatingChatMessages.scrollHeight;
}


// ================= SEND FLOATING CHAT MESSAGE =================

async function sendFloatingChat(message, currentPage = 1) {

    if (!floatingChatInput) return;

    floatingChatInput.disabled = true;

    try {

        const response = await api(
            "/api/chat",
            "POST",
            {
                message: message,
                page: currentPage
            }
        );

        displayFloatingMessage(
            response.reply || "No response available.",
            "bot"
        );

        // Show pagination when backend supports it
        if (
            chatbotPagination &&
            response.total_pages &&
            response.total_pages > 1
        ) {

            chatbotPagination.hidden = false;

            currentChatPage = response.page;

            chatPageInfo.textContent =
                `Page ${response.page} of ${response.total_pages}`;

            chatPrev.disabled =
                response.page <= 1;

            chatNext.disabled =
                response.page >= response.total_pages;

        } else if (chatbotPagination) {

            chatbotPagination.hidden = true;
        }

    } catch (error) {

        displayFloatingMessage(
            "Error: " + error.message,
            "bot"
        );

    } finally {

        floatingChatInput.disabled = false;

        floatingChatInput.focus();
    }
}


// ================= FLOATING CHAT FORM =================

if (floatingChatForm) {

    floatingChatForm.addEventListener("submit", async (e) => {

        e.preventDefault();

        const message = floatingChatInput.value.trim();

        if (!message) return;

        currentChatQuestion = message;

        currentChatPage = 1;

        if (chatbotPagination) {

            chatbotPagination.hidden = true;
        }

        displayFloatingMessage(message, "user");

        floatingChatInput.value = "";

        await sendFloatingChat(message, 1);
    });
}


// ================= PREVIOUS CHAT PAGE =================

if (chatPrev) {

    chatPrev.addEventListener("click", async () => {

        if (currentChatPage <= 1) return;

        chatPrev.disabled = true;

        await sendFloatingChat(
            currentChatQuestion,
            currentChatPage - 1
        );
    });
}


// ================= NEXT CHAT PAGE =================

if (chatNext) {

    chatNext.addEventListener("click", async () => {

        chatNext.disabled = true;

        await sendFloatingChat(
            currentChatQuestion,
            currentChatPage + 1
        );
    });
}


// ================= CHECK EXISTING LOGIN =================

// ================= FORCE LOGIN ON PAGE LOAD =================

async function initializeApp() {

    try {
        // Clear any previous login session
        await api("/api/logout", "POST");

    } catch (error) {
        console.error("Session cleanup failed:", error);
    }

    // Remove previous user information
    user = null;

    // Hide dashboard
    document.getElementById("app").hidden = true;

    // Display login screen
    document.getElementById("auth").hidden = false;

    // Hide floating chatbot
    document.body.classList.remove("chatbot-enabled");

    // Display login form
    authMode(false);
}

// Execute when application opens
initializeApp();


// ================= END OF INCIDENTIQ APP.JS =================