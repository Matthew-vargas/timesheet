from flask import Flask, render_template_string, jsonify, request, session, redirect, url_for
import os
from dotenv import load_dotenv
import pymongo
import bcrypt

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')

# Users that require PIN authentication
PIN_PROTECTED_USERS = ['Matthew Vargas', 'Joan', 'Sophia Cohen', 'Lauren Bullitt', 'Sophia vanGroningen']

# --- MongoDB connection ---
def connect_db():
    """Connect to MongoDB Atlas and return (timesheets, users, expenses, clients) collections."""
    mongo_uri = os.environ.get('MONGO_URI')
    if not mongo_uri:
        raise RuntimeError('MONGO_URI is not set. Add it to your .env file or Render environment variables.')
    try:
        client = pymongo.MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        # Verify the connection is live before returning
        client.server_info()
        db = client['OceansEdge']
        print('Connected to MongoDB: OceansEdge')
        return db['timesheets'], db['users'], db['expenses'], db['clients']
    except pymongo.errors.ServerSelectionTimeoutError as e:
        raise RuntimeError(f'Could not connect to MongoDB: {e}')

timesheets_collection, users_collection, expenses_collection, clients_collection = connect_db()

EXPENSE_CATEGORIES = ['Rent', 'Hosting', 'Software & Subscriptions', 'Other']


# --- PIN templates ---

PIN_SET_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Set Your PIN - Timesheet</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gradient-to-br from-blue-50 to-indigo-100 min-h-screen flex items-center justify-center">
    <div class="bg-white rounded-lg shadow-xl p-10 max-w-sm w-full">
        <div class="text-center mb-6">
            <div class="w-16 h-16 bg-blue-100 rounded-full flex items-center justify-center mx-auto mb-4">
                <svg class="w-8 h-8 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"></path>
                </svg>
            </div>
            <h1 class="text-2xl font-bold text-gray-800">Set Your PIN</h1>
            <p class="text-gray-500 mt-2 text-sm">Hi {{ username }}, create a 4-digit PIN to secure your account. Once set, this PIN is yours — keep it safe.</p>
        </div>

        {% if error %}
        <div class="mb-4 px-4 py-2 bg-red-50 border border-red-300 rounded-md text-red-700 text-sm text-center">
            {{ error }}
        </div>
        {% endif %}

        <form action="/pin/{{ username }}/set" method="POST" class="space-y-4">
            <div>
                <label class="block text-sm font-medium text-gray-700 mb-1">New PIN</label>
                <div class="relative">
                    <input
                        type="password"
                        id="pin"
                        name="pin"
                        maxlength="4"
                        inputmode="numeric"
                        autocomplete="new-password"
                        required
                        class="w-full px-4 py-3 pr-12 text-center text-2xl tracking-widest border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                        placeholder="••••"
                    />
                    <button type="button" onclick="togglePin('pin', 'eye-pin')" class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600">
                        <svg id="eye-pin" class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path>
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"></path>
                        </svg>
                    </button>
                </div>
            </div>
            <div>
                <label class="block text-sm font-medium text-gray-700 mb-1">Confirm PIN</label>
                <div class="relative">
                    <input
                        type="password"
                        id="pin_confirm"
                        name="pin_confirm"
                        maxlength="4"
                        inputmode="numeric"
                        autocomplete="new-password"
                        required
                        class="w-full px-4 py-3 pr-12 text-center text-2xl tracking-widest border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                        placeholder="••••"
                    />
                    <button type="button" onclick="togglePin('pin_confirm', 'eye-confirm')" class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600">
                        <svg id="eye-confirm" class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path>
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"></path>
                        </svg>
                    </button>
                </div>
            </div>
            <button
                type="submit"
                class="w-full bg-blue-600 hover:bg-blue-700 text-white font-semibold py-3 rounded-md transition-colors"
            >
                Set PIN
            </button>
        </form>
        <div class="mt-4 text-center">
            <a href="/" class="text-sm text-gray-400 hover:text-gray-600">← Back to user selection</a>
        </div>
    </div>
    <script>
        function togglePin(inputId, eyeId) {
            const input = document.getElementById(inputId);
            const eye = document.getElementById(eyeId);
            const isHidden = input.type === 'password';
            input.type = isHidden ? 'text' : 'password';
            eye.innerHTML = isHidden
                ? '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21"></path>'
                : '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"></path>';
        }
    </script>
</body>
</html>
"""

PIN_ENTRY_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Enter PIN - Timesheet</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gradient-to-br from-blue-50 to-indigo-100 min-h-screen flex items-center justify-center">
    <div class="bg-white rounded-lg shadow-xl p-10 max-w-sm w-full">
        <div class="text-center mb-6">
            <div class="w-16 h-16 bg-blue-100 rounded-full flex items-center justify-center mx-auto mb-4">
                <svg class="w-8 h-8 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z"></path>
                </svg>
            </div>
            <h1 class="text-2xl font-bold text-gray-800">Enter Your PIN</h1>
            <p class="text-gray-500 mt-1 text-sm">Welcome back, {{ username }}</p>
        </div>

        {% if error %}
        <div class="mb-4 px-4 py-2 bg-red-50 border border-red-300 rounded-md text-red-700 text-sm text-center">
            {{ error }}
        </div>
        {% endif %}

        <form action="/pin/{{ username }}/verify" method="POST" class="space-y-4">
            <div class="relative">
                <input
                    type="password"
                    id="pin"
                    name="pin"
                    maxlength="4"
                    inputmode="numeric"
                    autocomplete="current-password"
                    autofocus
                    required
                    class="w-full px-4 py-3 pr-12 text-center text-2xl tracking-widest border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                    placeholder="••••"
                />
                <button type="button" onclick="togglePin('pin', 'eye-pin')" class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600">
                    <svg id="eye-pin" class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path>
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"></path>
                    </svg>
                </button>
            </div>
            <button
                type="submit"
                class="w-full bg-blue-600 hover:bg-blue-700 text-white font-semibold py-3 rounded-md transition-colors"
            >
                Enter
            </button>
        </form>
        <div class="mt-4 text-center space-y-2">
            <a href="/pin/{{ username }}/reset" class="block text-sm text-blue-500 hover:text-blue-700">Forgot PIN?</a>
            <a href="/" class="block text-sm text-gray-400 hover:text-gray-600">← Back to user selection</a>
        </div>
    </div>
    <script>
        function togglePin(inputId, eyeId) {
            const input = document.getElementById(inputId);
            const eye = document.getElementById(eyeId);
            const isHidden = input.type === 'password';
            input.type = isHidden ? 'text' : 'password';
            eye.innerHTML = isHidden
                ? '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21"></path>'
                : '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"></path>';
        }
    </script>
</body>
</html>
"""

PIN_RESET_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Reset PIN - Timesheet</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gradient-to-br from-blue-50 to-indigo-100 min-h-screen flex items-center justify-center">
    <div class="bg-white rounded-lg shadow-xl p-10 max-w-sm w-full">
        <div class="text-center mb-6">
            <div class="w-16 h-16 bg-yellow-100 rounded-full flex items-center justify-center mx-auto mb-4">
                <svg class="w-8 h-8 text-yellow-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"></path>
                </svg>
            </div>
            <h1 class="text-2xl font-bold text-gray-800">Reset PIN</h1>
            <p class="text-gray-500 mt-2 text-sm">Set a new 4-digit PIN for {{ username }}.</p>
        </div>

        {% if error %}
        <div class="mb-4 px-4 py-2 bg-red-50 border border-red-300 rounded-md text-red-700 text-sm text-center">
            {{ error }}
            {% if show_login_link %}
            <div class="mt-2">
                <a href="/pin/{{ username }}/verify" class="text-blue-600 hover:text-blue-800 font-medium underline">Log in with my existing PIN instead</a>
            </div>
            {% endif %}
        </div>
        {% endif %}

        <form action="/pin/{{ username }}/reset" method="POST" class="space-y-4">
            <div>
                <label class="block text-sm font-medium text-gray-700 mb-1">New PIN</label>
                <div class="relative">
                    <input
                        type="password"
                        id="pin"
                        name="pin"
                        maxlength="4"
                        inputmode="numeric"
                        autocomplete="new-password"
                        autofocus
                        required
                        class="w-full px-4 py-3 pr-12 text-center text-2xl tracking-widest border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                        placeholder="••••"
                    />
                    <button type="button" onclick="togglePin('pin', 'eye-pin')" class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600">
                        <svg id="eye-pin" class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path>
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"></path>
                        </svg>
                    </button>
                </div>
            </div>
            <div>
                <label class="block text-sm font-medium text-gray-700 mb-1">Confirm PIN</label>
                <div class="relative">
                    <input
                        type="password"
                        id="pin_confirm"
                        name="pin_confirm"
                        maxlength="4"
                        inputmode="numeric"
                        autocomplete="new-password"
                        required
                        class="w-full px-4 py-3 pr-12 text-center text-2xl tracking-widest border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
                        placeholder="••••"
                    />
                    <button type="button" onclick="togglePin('pin_confirm', 'eye-confirm')" class="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600">
                        <svg id="eye-confirm" class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path>
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"></path>
                        </svg>
                    </button>
                </div>
            </div>
            <button
                type="submit"
                class="w-full bg-yellow-500 hover:bg-yellow-600 text-white font-semibold py-3 rounded-md transition-colors"
            >
                Reset PIN
            </button>
        </form>
        <div class="mt-4 text-center space-y-2">
            <a href="/pin/{{ username }}/verify" class="block text-sm text-blue-500 hover:text-blue-700">I remember my PIN — log in instead</a>
            <a href="/" class="block text-sm text-gray-400 hover:text-gray-600">← Back to user selection</a>
        </div>
    </div>
    <script>
        function togglePin(inputId, eyeId) {
            const input = document.getElementById(inputId);
            const eye = document.getElementById(eyeId);
            const isHidden = input.type === 'password';
            input.type = isHidden ? 'text' : 'password';
            eye.innerHTML = isHidden
                ? '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21"></path>'
                : '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"></path>';
        }
    </script>
</body>
</html>
"""

USER_SELECTION_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Select User - Timesheet</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gradient-to-br from-blue-50 to-indigo-100 min-h-screen flex items-center justify-center">
    <div class="bg-white rounded-lg shadow-xl p-12 max-w-md w-full">
        <h1 class="text-4xl font-bold text-gray-800 mb-2 text-center">Timesheet App</h1>
        <p class="text-gray-600 text-center mb-8">Select your user profile</p>

        <div class="space-y-4">
            <form action="/select-user" method="POST">
                <input type="hidden" name="user" value="Matthew Vargas">
                <button type="submit" class="w-full bg-blue-600 hover:bg-blue-700 text-white font-semibold py-4 px-6 rounded-lg transition-colors shadow-md hover:shadow-lg transform hover:scale-105 duration-200">
                    <div class="flex items-center justify-center gap-3">
                        <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"></path>
                        </svg>
                        <span class="text-xl">Matthew Vargas</span>
                    </div>
                </button>
            </form>

            <form action="/select-user" method="POST">
                <input type="hidden" name="user" value="Joan">
                <button type="submit" class="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-semibold py-4 px-6 rounded-lg transition-colors shadow-md hover:shadow-lg transform hover:scale-105 duration-200">
                    <div class="flex items-center justify-center gap-3">
                        <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"></path>
                        </svg>
                        <span class="text-xl">Joan</span>
                    </div>
                </button>
            </form>

            <form action="/select-user" method="POST">
                <input type="hidden" name="user" value="Sophia Cohen">
                <button type="submit" class="w-full bg-purple-600 hover:bg-purple-700 text-white font-semibold py-4 px-6 rounded-lg transition-colors shadow-md hover:shadow-lg transform hover:scale-105 duration-200">
                    <div class="flex items-center justify-center gap-3">
                        <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"></path>
                        </svg>
                        <span class="text-xl">Sophia Cohen</span>
                    </div>
                </button>
            </form>

            <form action="/select-user" method="POST">
                <input type="hidden" name="user" value="Lauren Bullitt">
                <button type="submit" class="w-full bg-teal-600 hover:bg-teal-700 text-white font-semibold py-4 px-6 rounded-lg transition-colors shadow-md hover:shadow-lg transform hover:scale-105 duration-200">
                    <div class="flex items-center justify-center gap-3">
                        <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"></path>
                        </svg>
                        <span class="text-xl">Lauren Bullitt</span>
                    </div>
                </button>
            </form>

            <form action="/select-user" method="POST">
                <input type="hidden" name="user" value="Sophia vanGroningen">
                <button type="submit" class="w-full bg-rose-600 hover:bg-rose-700 text-white font-semibold py-4 px-6 rounded-lg transition-colors shadow-md hover:shadow-lg transform hover:scale-105 duration-200">
                    <div class="flex items-center justify-center gap-3">
                        <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"></path>
                        </svg>
                        <span class="text-xl">Sophia vanGroningen</span>
                    </div>
                </button>
            </form>
        </div>
    </div>
</body>
</html>
"""

TIMESHEET_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Consulting Timesheet - {{ current_user }}</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        /* Screen: fixed column widths so Description gets all the leftover space */
        #entries-table { table-layout: fixed; width: 100%; min-width: 760px; }
        #entries-table .col-date { width: 9.75rem; }
        #entries-table .col-type { width: 7.5rem; }
        #entries-table .col-project { width: 13rem; }
        #entries-table .col-hours { width: 6.5rem; }
        #entries-table .col-action { width: 4.5rem; }
        .print-desc { display: none; }

        @media print {
            @page { margin: 0.5in; }
            .no-print { display: none !important; }
            body { print-color-adjust: exact; -webkit-print-color-adjust: exact; background: #fff !important; }
            #timesheet { max-width: none !important; padding: 0 !important; }
            #client { -webkit-appearance: none; appearance: none; }

            /* Percentage widths on paper; Description gets the most room */
            #entries-table { min-width: 0; }
            #entries-table .col-date { width: 14%; }
            #entries-table .col-type { width: 9%; }
            #entries-table .col-project { width: 17%; }
            #entries-table .col-hours { width: 11%; }
            /* Keep the "$" prefix clear of the expense amount */
            #entries-table td .relative > span { left: 0 !important; font-size: 11px; color: #111827; }
            #entries-table input.entry-amount { padding-left: 0.85em !important; }

            #entries-table th, #entries-table td {
                padding: 4px 6px !important;
                font-size: 11px;
                line-height: 1.35;
                vertical-align: top;
            }
            #entries-table tr { break-inside: avoid; page-break-inside: avoid; }
            #entries-table input, #entries-table select {
                padding: 0 !important;
                font-size: 11px;
                background: transparent !important;
                border: 0 !important;
            }
            #entries-table select { -webkit-appearance: none; appearance: none; }
            #entries-table input[type=date]::-webkit-calendar-picker-indicator { display: none; }
            #entries-table input[type=number]::-webkit-inner-spin-button,
            #entries-table input[type=number]::-webkit-outer-spin-button { -webkit-appearance: none; margin: 0; }

            /* Swap the fixed-height textarea for a text block that grows to fit */
            #entries-table textarea.entry-description { display: none !important; }
            #entries-table .print-desc {
                display: block;
                white-space: pre-wrap;
                overflow-wrap: anywhere;
            }
        }
    </style>
</head>
<body class="bg-gray-50">
    <div class="max-w-6xl mx-auto p-8 bg-white" id="timesheet">
        <div class="mb-8">
            <div class="flex justify-between items-center mb-6">
                <h1 class="text-3xl font-bold text-gray-800">Consulting Timesheet</h1>
                <div class="flex items-center gap-4 no-print">
                    <div class="bg-emerald-100 text-emerald-800 px-4 py-2 rounded-lg font-semibold">
                        <svg class="w-5 h-5 inline mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"></path>
                        </svg>
                        {{ current_user }}
                    </div>
                    <a href="/expenses" class="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg transition-colors text-sm font-medium">
                        Expenses
                    </a>
                    <a href="/switch-user" class="bg-gray-600 hover:bg-gray-700 text-white px-4 py-2 rounded-lg transition-colors text-sm">
                        Switch User
                    </a>
                </div>
            </div>

            <div class="grid grid-cols-4 gap-6 mb-6">
                <div class="col-span-4">
                    <label class="block text-sm font-medium text-gray-700 mb-2">
                        Title <span class="text-gray-400 font-normal">(optional — used in exported filename)</span>
                    </label>
                    <input
                        type="text"
                        id="sheet-title"
                        class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        placeholder="e.g. October Consulting"
                    />
                </div>

                <div class="col-span-2">
                    <label class="block text-sm font-medium text-gray-700 mb-2">
                        Consultant Name
                    </label>
                    <input
                        type="text"
                        id="consultant"
                        class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        placeholder="Your name"
                        value="{{ current_user }}"
                    />
                </div>

                <div class="col-span-2">
                    <label class="block text-sm font-medium text-gray-700 mb-2">
                        Client Name
                    </label>
                    <div class="flex gap-2">
                        <select
                            id="client"
                            onchange="onClientChange(this)"
                            class="flex-1 min-w-0 px-3 py-2 border border-gray-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        ></select>
                        <button type="button" id="edit-client-btn" onclick="openEditClient()" disabled
                            title="Edit or delete this client"
                            class="no-print px-3 py-2 border border-gray-300 rounded-md text-gray-600 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed">
                            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"></path>
                            </svg>
                        </button>
                    </div>
                    <div id="new-client-row" class="hidden flex gap-2 mt-2 no-print">
                        <input
                            type="text"
                            id="new-client-input"
                            maxlength="100"
                            placeholder="New client name"
                            onkeydown="clientInputKey(event)"
                            class="flex-1 px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        />
                        <button type="button" onclick="addNewClient()" class="px-4 py-2 bg-emerald-600 text-white text-sm rounded-md hover:bg-emerald-700">Add</button>
                        <button type="button" onclick="cancelNewClient()" class="px-3 py-2 bg-gray-200 text-gray-700 text-sm rounded-md hover:bg-gray-300">Cancel</button>
                    </div>
                </div>

                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Period From</label>
                    <input
                        type="date"
                        id="period-from"
                        class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        onchange="updatePeriodString()"
                    />
                </div>

                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Period To</label>
                    <input
                        type="date"
                        id="period-to"
                        class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        onchange="updatePeriodString()"
                    />
                </div>

                <div class="col-span-2">
                    <label class="block text-sm font-medium text-gray-700 mb-2">
                        Hourly Rate ($)
                    </label>
                    <input
                        type="number"
                        id="rate"
                        class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        placeholder="150.00"
                        step="0.01"
                        oninput="calculateTotals()"
                    />
                </div>

                <input type="hidden" id="period" />
            </div>
        </div>

        <div class="mb-6">
            <div class="overflow-x-auto">
                <table id="entries-table" class="w-full border-collapse">
                    <thead>
                        <tr class="bg-gray-100">
                            <th class="col-date border border-gray-300 px-4 py-3 text-left text-sm font-semibold text-gray-700">
                                Date
                            </th>
                            <th class="col-type border border-gray-300 px-4 py-3 text-left text-sm font-semibold text-gray-700">
                                Type
                            </th>
                            <th class="col-project border border-gray-300 px-4 py-3 text-left text-sm font-semibold text-gray-700">
                                Project/Task
                            </th>
                            <th class="col-desc border border-gray-300 px-4 py-3 text-left text-sm font-semibold text-gray-700">
                                Description
                            </th>
                            <th class="col-hours border border-gray-300 px-2 py-3 text-left text-sm font-semibold text-gray-700">
                                Hours / Amount
                            </th>
                            <th class="col-action border border-gray-300 px-4 py-3 text-center text-sm font-semibold text-gray-700 no-print">
                                Action
                            </th>
                        </tr>
                    </thead>
                    <tbody id="entries-tbody">
                    </tbody>
                </table>
            </div>

            <button
                onclick="addEntry()"
                class="mt-4 flex items-center gap-2 px-4 py-2 bg-emerald-600 text-white rounded-md hover:bg-emerald-700 transition-colors no-print"
            >
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"></path>
                </svg>
                Add Row
            </button>
        </div>

        <div class="border-t-2 border-gray-300 pt-4">
            <div class="flex justify-end">
                <div class="w-80">
                    <div class="flex justify-between items-center mb-2 pb-2">
                        <span class="text-lg font-semibold text-gray-700">Total Hours:</span>
                        <span class="text-2xl font-bold text-gray-900" id="total-hours">0.00</span>
                    </div>
                    <div class="flex justify-between items-center pt-2 border-t border-gray-300" id="total-amount-row" style="display: none;">
                        <span class="text-lg font-semibold text-gray-700">Total Amount:</span>
                        <span class="text-2xl font-bold text-emerald-700" id="total-amount">$0.00</span>
                    </div>
                </div>
            </div>
        </div>

        <div id="editing-banner" class="hidden mb-4 px-4 py-2 bg-yellow-50 border border-yellow-300 rounded-md text-yellow-800 text-sm font-medium no-print">
            ✏️ Editing existing timesheet — <strong>Save Timesheet</strong> will overwrite it, or use <strong>Save as New</strong> to create a copy.
        </div>

        <div class="mt-8 flex gap-4 no-print flex-wrap">
            <button
                onclick="saveTimesheet()"
                class="flex items-center gap-2 px-6 py-3 bg-emerald-600 text-white rounded-md hover:bg-emerald-700 transition-colors font-medium"
            >
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7H5a2 2 0 00-2 2v9a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-3m-1 4l-3 3m0 0l-3-3m3 3V4"></path>
                </svg>
                Save Timesheet
            </button>

            <button
                id="save-as-new-btn"
                onclick="saveAsNew()"
                class="hidden flex items-center gap-2 px-6 py-3 bg-orange-500 text-white rounded-md hover:bg-orange-600 transition-colors font-medium"
            >
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7v8a2 2 0 002 2h6M8 7V5a2 2 0 012-2h4.586a1 1 0 01.707.293l4.414 4.414a1 1 0 01.293.707V15a2 2 0 01-2 2h-2M8 7H6a2 2 0 00-2 2v10a2 2 0 002 2h8a2 2 0 002-2v-2"></path>
                </svg>
                Save as New
            </button>

            <button
                onclick="handlePrint()"
                class="flex items-center gap-2 px-6 py-3 bg-green-600 text-white rounded-md hover:bg-green-700 transition-colors font-medium"
            >
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"></path>
                </svg>
                Print / Save as PDF
            </button>

            <button
                onclick="showSavedTimesheets()"
                class="flex items-center gap-2 px-6 py-3 bg-purple-600 text-white rounded-md hover:bg-purple-700 transition-colors font-medium"
            >
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path>
                </svg>
                View Saved Timesheets
            </button>
        </div>

        <div class="mt-8 pt-6 border-t border-gray-300">
            <p class="text-sm text-gray-600 mb-4">Consultant Signature: ___________________________ Date: ___________</p>
            <p class="text-sm text-gray-600">Client Approval: ___________________________ Date: ___________</p>
        </div>
    </div>

    <div id="modal" class="fixed inset-0 bg-black bg-opacity-50 hidden items-center justify-center z-50 no-print" onclick="closeModal(event)">
        <div class="bg-white rounded-lg p-6 max-w-4xl w-full mx-4 max-h-[80vh] overflow-y-auto" onclick="event.stopPropagation()">
            <div class="flex justify-between items-center mb-4">
                <h2 class="text-2xl font-bold text-gray-800">Saved Timesheets</h2>
                <button onclick="closeModal()" class="text-gray-600 hover:text-gray-800">
                    <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                    </svg>
                </button>
            </div>
            <div id="saved-timesheets-list"></div>
        </div>
    </div>

    <!-- Edit / delete client -->
    <div id="client-modal" class="fixed inset-0 bg-black bg-opacity-50 hidden items-center justify-center z-50 no-print" onclick="closeClientModal(event)">
        <div class="bg-white rounded-lg p-6 max-w-md w-full mx-4" onclick="event.stopPropagation()">
            <h2 class="text-xl font-bold text-gray-800 mb-4">Edit Client</h2>
            <label class="block text-sm font-medium text-gray-700 mb-2">Client name</label>
            <input type="text" id="edit-client-input" maxlength="100" onkeydown="editClientKey(event)"
                class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            <p class="text-xs text-gray-500 mt-2">Renaming also updates this client on all of your saved timesheets and expense reports.</p>
            <p id="edit-client-error" class="hidden text-sm text-red-600 mt-2"></p>
            <div class="flex justify-between items-center mt-6">
                <button type="button" onclick="deleteClient()" class="px-4 py-2 bg-red-600 text-white text-sm rounded-md hover:bg-red-700">Delete</button>
                <div class="flex gap-2">
                    <button type="button" onclick="closeClientModal()" class="px-4 py-2 bg-gray-200 text-gray-700 text-sm rounded-md hover:bg-gray-300">Cancel</button>
                    <button type="button" onclick="saveClientEdit()" class="px-4 py-2 bg-emerald-600 text-white text-sm rounded-md hover:bg-emerald-700">Save</button>
                </div>
            </div>
        </div>
    </div>

    <script>
        let entryId = 0;
        let currentTimesheetId = null;

        function addEntry(type) {
            entryId++;
            const tbody = document.getElementById('entries-tbody');
            const row = document.createElement('tr');
            row.className = 'hover:bg-gray-50';
            row.id = 'entry-' + entryId;
            const currentType = type || 'hours';
            const isExpense = currentType === 'expense';
            row.innerHTML =
                '<td class="border border-gray-300 px-2 py-2">' +
                    '<input type="date" class="entry-date w-full px-2 py-1 border-0 focus:outline-none focus:ring-1 focus:ring-emerald-500 rounded" />' +
                '</td>' +
                '<td class="border border-gray-300 px-2 py-2">' +
                    '<select class="entry-type w-full px-2 py-1 border border-gray-200 focus:outline-none focus:ring-1 focus:ring-emerald-500 rounded bg-white text-sm" onchange="toggleEntryType(this, ' + entryId + ')">' +
                        '<option value="hours"' + (!isExpense ? ' selected' : '') + '>Hours</option>' +
                        '<option value="expense"' + (isExpense ? ' selected' : '') + '>Expense</option>' +
                    '</select>' +
                '</td>' +
                '<td class="border border-gray-300 px-2 py-2">' +
                    '<input type="text" class="entry-project w-full px-2 py-1 border-0 focus:outline-none focus:ring-1 focus:ring-emerald-500 rounded" placeholder="Project name" />' +
                '</td>' +
                '<td class="border border-gray-300 px-2 py-2">' +
                    '<textarea class="entry-description w-full px-2 py-1 border-0 focus:outline-none focus:ring-1 focus:ring-emerald-500 rounded resize-y min-h-[2.5rem]" placeholder="Work description" rows="2"></textarea>' +
                '</td>' +
                '<td class="border border-gray-300 px-2 py-2">' +
                    '<div class="relative">' +
                        (isExpense ? '<span class="absolute left-2 top-1/2 -translate-y-1/2 text-gray-500 text-sm">$</span>' : '') +
                        '<input type="number" ' +
                            'class="' + (isExpense ? 'expense-input entry-amount' : 'hours-input entry-hours') + ' w-full px-2 py-1 ' + (isExpense ? 'pl-5' : '') + ' border-0 focus:outline-none focus:ring-1 focus:ring-emerald-500 rounded" ' +
                            'placeholder="' + (isExpense ? '0.00' : '0.0') + '" ' +
                            'step="' + (isExpense ? '0.01' : '0.25') + '" ' +
                            'min="0" ' +
                            'oninput="calculateTotals()" />' +
                    '</div>' +
                '</td>' +
                '<td class="border border-gray-300 px-2 py-2 text-center no-print">' +
                    '<button onclick="removeEntry(' + entryId + ')" class="text-red-600 hover:text-red-800 p-1">' +
                        '<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">' +
                            '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path>' +
                        '</svg>' +
                    '</button>' +
                '</td>';
            tbody.appendChild(row);
        }

        function toggleEntryType(select, id) {
            const row = document.getElementById('entry-' + id);
            const isExpense = select.value === 'expense';
            const cell = row.querySelector('td:nth-child(5)');
            cell.innerHTML =
                '<div class="relative">' +
                    (isExpense ? '<span class="absolute left-2 top-1/2 -translate-y-1/2 text-gray-500 text-sm">$</span>' : '') +
                    '<input type="number" ' +
                        'class="' + (isExpense ? 'expense-input entry-amount' : 'hours-input entry-hours') + ' w-full px-2 py-1 ' + (isExpense ? 'pl-5' : '') + ' border-0 focus:outline-none focus:ring-1 focus:ring-emerald-500 rounded" ' +
                        'placeholder="' + (isExpense ? '0.00' : '0.0') + '" ' +
                        'step="' + (isExpense ? '0.01' : '0.25') + '" ' +
                        'min="0" ' +
                        'oninput="calculateTotals()" />' +
                '</div>';
            calculateTotals();
        }

        function removeEntry(id) {
            const row = document.getElementById('entry-' + id);
            if (row) {
                row.remove();
                calculateTotals();
            }
        }

        // Before printing, mirror each Description textarea into a plain block that
        // grows with its text, so nothing is clipped in the exported PDF.
        function preparePrint() {
            document.querySelectorAll('textarea.entry-description').forEach(function(ta) {
                let mirror = ta.nextElementSibling;
                if (!mirror || !mirror.classList.contains('print-desc')) {
                    mirror = document.createElement('div');
                    mirror.className = 'print-desc';
                    ta.insertAdjacentElement('afterend', mirror);
                }
                mirror.textContent = ta.value;
            });
        }
        window.addEventListener('beforeprint', preparePrint);

        // ---- Client list (per user, stored server-side) ----
        let clientList = [];
        let lastClient = '';

        async function loadClients() {
            try {
                const res = await fetch('/api/clients');
                if (res.ok) clientList = await res.json();
            } catch (e) { clientList = []; }
            renderClientOptions(document.getElementById('client').value);
        }

        function renderClientOptions(selected) {
            const sel = document.getElementById('client');
            sel.innerHTML = '';
            const addOpt = function(value, label) {
                const o = document.createElement('option');
                o.value = value;
                o.textContent = label;
                sel.appendChild(o);
            };
            addOpt('', 'Select client...');
            clientList.forEach(function(c) { addOpt(c, c); });
            // A loaded sheet's client stays selectable even if it is not in the list
            if (selected && clientList.indexOf(selected) === -1) addOpt(selected, selected);
            addOpt('__new__', '+ Add new client...');
            sel.value = selected || '';
            lastClient = sel.value;
            updateClientButton();
        }

        function setClient(name) { renderClientOptions(name || ''); }

        function onClientChange(sel) {
            if (sel.value === '__new__') {
                sel.value = lastClient;
                const row = document.getElementById('new-client-row');
                row.classList.remove('hidden');
                document.getElementById('new-client-input').focus();
            } else {
                lastClient = sel.value;
                updateClientButton();
            }
        }

        function clientInputKey(event) {
            if (event.key === 'Enter') { event.preventDefault(); addNewClient(); }
            else if (event.key === 'Escape') { cancelNewClient(); }
        }

        function cancelNewClient() {
            document.getElementById('new-client-input').value = '';
            document.getElementById('new-client-row').classList.add('hidden');
        }

        async function addNewClient() {
            const name = document.getElementById('new-client-input').value.trim();
            if (!name) return;
            try {
                const res = await fetch('/api/clients', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name: name })
                });
                const data = await res.json();
                if (!res.ok) { alert(data.error || 'Could not add client.'); return; }
                clientList = data.clients;
                renderClientOptions(data.name);
                cancelNewClient();
            } catch (e) { alert('Error adding client: ' + e.message); }
        }

        // ---- Edit / delete a client ----
        let editingClient = '';

        function updateClientButton() {
            document.getElementById('edit-client-btn').disabled = !document.getElementById('client').value;
        }

        function showClientError(msg) {
            const el = document.getElementById('edit-client-error');
            el.textContent = msg;
            el.classList.toggle('hidden', !msg);
        }

        function openEditClient() {
            const current = document.getElementById('client').value;
            if (!current) return;
            editingClient = current;
            const input = document.getElementById('edit-client-input');
            input.value = current;
            showClientError('');
            const modal = document.getElementById('client-modal');
            modal.classList.remove('hidden');
            modal.classList.add('flex');
            input.focus();
            input.select();
        }

        function closeClientModal(event) {
            if (!event || event.target.id === 'client-modal') {
                const modal = document.getElementById('client-modal');
                modal.classList.add('hidden');
                modal.classList.remove('flex');
            }
        }

        function editClientKey(event) {
            if (event.key === 'Enter') { event.preventDefault(); saveClientEdit(); }
            else if (event.key === 'Escape') { closeClientModal(); }
        }

        async function saveClientEdit() {
            const newName = document.getElementById('edit-client-input').value.trim();
            if (!newName) { showClientError('Client name cannot be empty.'); return; }
            if (newName === editingClient) { closeClientModal(); return; }
            try {
                const res = await fetch('/api/clients', {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name: editingClient, new_name: newName })
                });
                const data = await res.json();
                if (!res.ok) { showClientError(data.error || 'Could not update client.'); return; }
                clientList = data.clients;
                renderClientOptions(data.name);
                closeClientModal();
            } catch (e) { showClientError('Error: ' + e.message); }
        }

        async function deleteClient() {
            if (!confirm('Delete client "' + editingClient + '"?')) return;
            try {
                const res = await fetch('/api/clients', {
                    method: 'DELETE',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name: editingClient })
                });
                const data = await res.json();
                if (!res.ok) { showClientError(data.error || 'Could not delete client.'); return; }
                clientList = data.clients;
                renderClientOptions('');
                closeClientModal();
            } catch (e) { showClientError('Error: ' + e.message); }
        }

        loadClients();

        function calculateTotals() {
            let totalHours = 0;
            let totalExpenses = 0;

            document.querySelectorAll('.hours-input').forEach(function(input) {
                totalHours += parseFloat(input.value) || 0;
            });

            document.querySelectorAll('.expense-input').forEach(function(input) {
                totalExpenses += parseFloat(input.value) || 0;
            });

            document.getElementById('total-hours').textContent = totalHours.toFixed(2);

            const rate = parseFloat(document.getElementById('rate').value) || 0;
            const hoursAmount = totalHours * rate;
            const totalAmount = hoursAmount + totalExpenses;

            if (rate > 0 || totalExpenses > 0) {
                document.getElementById('total-amount').textContent = '$' + totalAmount.toFixed(2);
                document.getElementById('total-amount-row').style.display = 'flex';
            } else {
                document.getElementById('total-amount-row').style.display = 'none';
            }
        }

        function updatePeriodString() {
            const fromVal = document.getElementById('period-from').value;
            const toVal = document.getElementById('period-to').value;
            let periodStr = '';
            if (fromVal && toVal) {
                const fromDate = new Date(fromVal + 'T00:00:00');
                const toDate = new Date(toVal + 'T00:00:00');
                const fmt = { month: 'short', day: 'numeric' };
                periodStr = fromDate.toLocaleDateString('en-US', fmt) + ' - ' + toDate.toLocaleDateString('en-US', fmt);
            }
            document.getElementById('period').value = periodStr;
        }

        function buildTimesheetPayload(overrideId) {
            const title = document.getElementById('sheet-title').value.trim();
            const consultant = document.getElementById('consultant').value;
            const client = document.getElementById('client').value;
            const periodFrom = document.getElementById('period-from').value;
            const periodTo = document.getElementById('period-to').value;
            const rate = document.getElementById('rate').value;

            if (!consultant || !client || !periodFrom || !periodTo) {
                alert('Please fill in Consultant Name, Client Name, and both Period dates before saving.');
                return null;
            }

            // Build human-readable period string
            const fromDate = new Date(periodFrom + 'T00:00:00');
            const toDate = new Date(periodTo + 'T00:00:00');
            const fmt = { month: 'short', day: 'numeric' };
            const period = fromDate.toLocaleDateString('en-US', fmt) + ' - ' + toDate.toLocaleDateString('en-US', fmt);

            const entries = [];
            const rows = document.querySelectorAll('#entries-tbody tr');
            rows.forEach(function(row) {
                const date = row.querySelector('.entry-date').value;
                const typeSelect = row.querySelector('.entry-type');
                const entryType = typeSelect ? typeSelect.value : 'hours';
                const project = row.querySelector('.entry-project').value;
                const description = row.querySelector('.entry-description').value;
                const hoursInput = row.querySelector('.entry-hours');
                const amountInput = row.querySelector('.entry-amount');
                const value = entryType === 'expense'
                    ? (parseFloat(amountInput ? amountInput.value : 0) || 0)
                    : (parseFloat(hoursInput ? hoursInput.value : 0) || 0);

                if (date || project || description || value) {
                    entries.push({
                        date: date,
                        type: entryType,
                        project: project,
                        description: description,
                        hours: entryType === 'hours' ? value : 0,
                        amount: entryType === 'expense' ? value : 0
                    });
                }
            });

            if (entries.length === 0) {
                alert('Please add at least one time entry before saving.');
                return null;
            }

            let totalHours = 0;
            let totalExpenses = 0;
            entries.forEach(function(e) {
                totalHours += e.hours || 0;
                totalExpenses += e.amount || 0;
            });
            const rateVal = parseFloat(rate) || 0;
            const totalAmount = (totalHours * rateVal) + totalExpenses;

            return {
                id: overrideId !== undefined ? overrideId : Date.now(),
                savedDate: new Date().toISOString(),
                title: title,
                consultant: consultant,
                client: client,
                period: period,
                periodFrom: periodFrom,
                periodTo: periodTo,
                rate: rateVal,
                entries: entries,
                totalHours: totalHours,
                totalAmount: totalAmount
            };
        }

        async function saveTimesheet() {
            const isUpdate = currentTimesheetId !== null;
            const timesheet = buildTimesheetPayload(isUpdate ? currentTimesheetId : undefined);
            if (!timesheet) return;

            try {
                const url = isUpdate ? '/api/timesheets/' + currentTimesheetId : '/api/timesheets';
                const method = isUpdate ? 'PUT' : 'POST';

                const response = await fetch(url, {
                    method: method,
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(timesheet)
                });

                if (response.ok) {
                    currentTimesheetId = timesheet.id;
                    alert(isUpdate ? 'Timesheet updated successfully!' : 'Timesheet saved successfully!');
                    updateEditingBanner();
                } else {
                    alert('Error saving timesheet');
                }
            } catch (error) {
                alert('Error saving timesheet: ' + error.message);
            }
        }

        async function saveAsNew() {
            const timesheet = buildTimesheetPayload();  // always generates a fresh Date.now() id
            if (!timesheet) return;

            try {
                const response = await fetch('/api/timesheets', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(timesheet)
                });

                if (response.ok) {
                    currentTimesheetId = timesheet.id;
                    alert('Saved as a new timesheet!');
                    updateEditingBanner();
                } else {
                    alert('Error saving new timesheet');
                }
            } catch (error) {
                alert('Error saving new timesheet: ' + error.message);
            }
        }

        async function showSavedTimesheets() {
            try {
                const response = await fetch('/api/timesheets');
                const db = await response.json();
                const listDiv = document.getElementById('saved-timesheets-list');

                // Most recently created/updated first (savedDate refreshes on every save)
                db.sort(function(a, b) {
                    return (Date.parse(b.savedDate) || b.id || 0) - (Date.parse(a.savedDate) || a.id || 0);
                });

                if (db.length === 0) {
                    listDiv.innerHTML = '<p class="text-gray-600 text-center py-8">No saved timesheets yet.</p>';
                } else {
                    let html = '<div class="space-y-4">';
                    db.forEach(function(timesheet, index) {
                        const savedDate = new Date(timesheet.savedDate).toLocaleString();
                        html +=
                            '<div class="border border-gray-300 rounded-lg p-4 hover:bg-gray-50">' +
                                '<div class="flex justify-between items-start mb-2">' +
                                    '<div>' +
                                        (timesheet.title ? '<p class="text-xs font-semibold text-emerald-600 uppercase tracking-wide mb-1">' + timesheet.title + '</p>' : '') +
                                        '<h3 class="font-semibold text-lg text-gray-800">' + timesheet.client + '</h3>' +
                                        '<p class="text-sm text-gray-600">Consultant: ' + timesheet.consultant + '</p>' +
                                        '<p class="text-sm text-gray-600">Period: ' + timesheet.period + '</p>' +
                                        '<p class="text-xs text-gray-500 mt-1">Saved: ' + savedDate + '</p>' +
                                    '</div>' +
                                    '<div class="text-right">' +
                                        '<p class="text-lg font-bold text-gray-800">' + timesheet.totalHours.toFixed(2) + ' hrs</p>' +
                                        (timesheet.totalAmount > 0 ? '<p class="text-md font-semibold text-emerald-700">$' + timesheet.totalAmount.toFixed(2) + '</p>' : '') +
                                    '</div>' +
                                '</div>' +
                                '<div class="flex gap-2 mt-3">' +
                                    '<button onclick="loadTimesheet(' + timesheet.id + ')" class="px-3 py-1 bg-emerald-600 text-white text-sm rounded hover:bg-emerald-700">Load</button>' +
                                    '<button onclick="deleteTimesheet(' + timesheet.id + ')" class="px-3 py-1 bg-red-600 text-white text-sm rounded hover:bg-red-700">Delete</button>' +
                                '</div>' +
                            '</div>';
                    });
                    html += '</div>';
                    listDiv.innerHTML = html;
                }

                document.getElementById('modal').classList.remove('hidden');
                document.getElementById('modal').classList.add('flex');
            } catch (error) {
                alert('Error loading timesheets: ' + error.message);
            }
        }

        async function loadTimesheet(id) {
            try {
                const response = await fetch('/api/timesheets');
                const db = await response.json();
                const timesheet = db.find(function(t) { return t.id === id; });

                if (!timesheet) {
                    alert('Could not find that timesheet.');
                    return;
                }

                document.getElementById('sheet-title').value = timesheet.title || '';
                document.getElementById('consultant').value = timesheet.consultant;
                setClient(timesheet.client);
                document.getElementById('rate').value = timesheet.rate;

                // Restore period date fields
                if (timesheet.periodFrom && timesheet.periodTo) {
                    document.getElementById('period-from').value = timesheet.periodFrom;
                    document.getElementById('period-to').value = timesheet.periodTo;
                } else {
                    // Legacy fallback: period was a freeform string, leave dates blank
                    document.getElementById('period-from').value = '';
                    document.getElementById('period-to').value = '';
                }
                updatePeriodString();

                document.getElementById('entries-tbody').innerHTML = '';
                entryId = 0;

                timesheet.entries.forEach(function(entry) {
                    const entryType = entry.type || 'hours';
                    addEntry(entryType);
                    const row = document.getElementById('entry-' + entryId);
                    row.querySelector('.entry-date').value = entry.date;
                    row.querySelector('.entry-project').value = entry.project;
                    row.querySelector('.entry-description').value = entry.description;
                    if (entryType === 'expense') {
                        const amountInput = row.querySelector('.entry-amount');
                        if (amountInput) amountInput.value = entry.amount || 0;
                    } else {
                        const hoursInput = row.querySelector('.entry-hours');
                        if (hoursInput) hoursInput.value = entry.hours || 0;
                    }
                });

                currentTimesheetId = timesheet.id;
                calculateTotals();
                updateEditingBanner();
                closeModal();
            } catch (error) {
                alert('Error loading timesheet: ' + error.message);
            }
        }

        async function deleteTimesheet(id) {
            if (confirm('Are you sure you want to delete this timesheet?')) {
                try {
                    const response = await fetch('/api/timesheets/' + id, {
                        method: 'DELETE'
                    });

                    if (response.ok) {
                        showSavedTimesheets();
                    } else {
                        alert('Error deleting timesheet');
                    }
                } catch (error) {
                    alert('Error deleting timesheet: ' + error.message);
                }
            }
        }

        function closeModal(event) {
            if (!event || event.target.id === 'modal') {
                document.getElementById('modal').classList.add('hidden');
                document.getElementById('modal').classList.remove('flex');
            }
        }

        function updateEditingBanner() {
            const banner = document.getElementById('editing-banner');
            const saveAsNewBtn = document.getElementById('save-as-new-btn');
            if (currentTimesheetId !== null) {
                banner.classList.remove('hidden');
                saveAsNewBtn.classList.remove('hidden');
            } else {
                banner.classList.add('hidden');
                saveAsNewBtn.classList.add('hidden');
            }
        }

        function handlePrint() {
            const title = document.getElementById('sheet-title').value.trim();
            const client = document.getElementById('client').value.trim();
            const periodFrom = document.getElementById('period-from').value;
            const periodTo = document.getElementById('period-to').value;
            const originalTitle = document.title;

            // Build filename: title_client_periodFrom_periodTo or client_periodFrom_periodTo
            let filename = '';
            if (title) {
                filename = title;
            } else {
                const parts = [];
                if (client) parts.push(client);
                if (periodFrom) parts.push(periodFrom);
                if (periodTo && periodTo !== periodFrom) parts.push(periodTo);
                filename = parts.join('_');
            }
            if (filename) {
                document.title = filename.replace(/[^a-zA-Z0-9_.\\-]/g, '_');
            }

            setTimeout(function() {
                window.print();
                document.title = originalTitle;
            }, 100);
        }

        addEntry();
    </script>
</body>
</html>
"""

EXPENSE_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Expense Report - {{ current_user }}</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        /* Screen: fixed column widths so Description gets all the leftover space */
        #entries-table { table-layout: fixed; width: 100%; min-width: 760px; }
        #entries-table .col-date { width: 9.75rem; }
        #entries-table .col-category { width: 13.5rem; }
        #entries-table .col-amount { width: 8rem; }
        #entries-table .col-action { width: 4.5rem; }
        .print-desc { display: none; }
        /* Amount still to be entered on a copied row */
        .needs-amount { background-color: #fef3c7; }

        @media print {
            @page { margin: 0.5in; }
            .no-print { display: none !important; }
            body { print-color-adjust: exact; -webkit-print-color-adjust: exact; background: #fff !important; }
            #expense-report { max-width: none !important; padding: 0 !important; }
            #client { -webkit-appearance: none; appearance: none; }

            #entries-table { table-layout: fixed; width: 100%; min-width: 0; }
            #entries-table .col-date { width: 15%; }
            #entries-table .col-category { width: 20%; }
            #entries-table .col-amount { width: 13%; }
            /* Keep the "$" prefix clear of the amount */
            #entries-table td .relative > span { left: 0 !important; font-size: 11px; color: #111827; }
            #entries-table input.entry-amount { padding-left: 0.85em !important; }

            #entries-table th, #entries-table td {
                padding: 4px 6px !important;
                font-size: 11px;
                line-height: 1.35;
                vertical-align: top;
            }
            #entries-table tr { break-inside: avoid; page-break-inside: avoid; }
            #entries-table input, #entries-table select {
                padding: 0 !important;
                font-size: 11px;
                background: transparent !important;
                border: 0 !important;
            }
            #entries-table select { -webkit-appearance: none; appearance: none; }
            #entries-table input[type=date]::-webkit-calendar-picker-indicator { display: none; }
            #entries-table input[type=number]::-webkit-inner-spin-button,
            #entries-table input[type=number]::-webkit-outer-spin-button { -webkit-appearance: none; margin: 0; }

            #entries-table textarea.entry-description { display: none !important; }
            #entries-table .print-desc {
                display: block;
                white-space: pre-wrap;
                overflow-wrap: anywhere;
            }
        }
    </style>
</head>
<body class="bg-gray-50">
    <div class="max-w-6xl mx-auto p-8 bg-white" id="expense-report">
        <div class="mb-8">
            <div class="flex justify-between items-center mb-6">
                <h1 class="text-3xl font-bold text-gray-800">Expense Report</h1>
                <div class="flex items-center gap-4 no-print">
                    <div class="bg-emerald-100 text-emerald-800 px-4 py-2 rounded-lg font-semibold">
                        <svg class="w-5 h-5 inline mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"></path>
                        </svg>
                        {{ current_user }}
                    </div>
                    <a href="/timesheet" class="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg transition-colors text-sm font-medium">
                        Timesheets
                    </a>
                    <a href="/switch-user" class="bg-gray-600 hover:bg-gray-700 text-white px-4 py-2 rounded-lg transition-colors text-sm">
                        Switch User
                    </a>
                </div>
            </div>

            <div class="grid grid-cols-4 gap-6 mb-6">
                <div class="col-span-4">
                    <label class="block text-sm font-medium text-gray-700 mb-2">Title <span class="text-gray-400 font-normal">(optional — used in exported filename)</span></label>
                    <input type="text" id="sheet-title"
                        class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        placeholder="e.g. October Expenses" />
                </div>
                <div class="col-span-2">
                    <label class="block text-sm font-medium text-gray-700 mb-2">Submitted By</label>
                    <input type="text" id="submitted-by"
                        class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        value="{{ current_user }}" />
                </div>
                <div class="col-span-2">
                    <label class="block text-sm font-medium text-gray-700 mb-2">Client</label>
                    <div class="flex gap-2">
                        <select id="client" onchange="onClientChange(this)"
                            class="flex-1 min-w-0 px-3 py-2 border border-gray-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-emerald-500"></select>
                        <button type="button" id="edit-client-btn" onclick="openEditClient()" disabled
                            title="Edit or delete this client"
                            class="no-print px-3 py-2 border border-gray-300 rounded-md text-gray-600 hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed">
                            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z"></path>
                            </svg>
                        </button>
                    </div>
                    <div id="new-client-row" class="hidden flex gap-2 mt-2 no-print">
                        <input type="text" id="new-client-input" maxlength="100" placeholder="New client name"
                            onkeydown="clientInputKey(event)"
                            class="flex-1 px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500" />
                        <button type="button" onclick="addNewClient()" class="px-4 py-2 bg-emerald-600 text-white text-sm rounded-md hover:bg-emerald-700">Add</button>
                        <button type="button" onclick="cancelNewClient()" class="px-3 py-2 bg-gray-200 text-gray-700 text-sm rounded-md hover:bg-gray-300">Cancel</button>
                    </div>
                </div>
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Period From</label>
                    <input type="date" id="period-from"
                        class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        onchange="updatePeriodString()" />
                </div>
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Period To</label>
                    <input type="date" id="period-to"
                        class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500"
                        onchange="updatePeriodString()" />
                </div>
                <div class="col-span-2"></div>
                <input type="hidden" id="period" />
            </div>
        </div>

        <div class="mb-6">
            <div class="overflow-x-auto">
                <table id="entries-table" class="w-full border-collapse">
                    <thead>
                        <tr class="bg-gray-100">
                            <th class="col-date border border-gray-300 px-4 py-3 text-left text-sm font-semibold text-gray-700">Date</th>
                            <th class="col-category border border-gray-300 px-4 py-3 text-left text-sm font-semibold text-gray-700">Category</th>
                            <th class="col-desc border border-gray-300 px-4 py-3 text-left text-sm font-semibold text-gray-700">Description</th>
                            <th class="col-amount border border-gray-300 px-4 py-3 text-left text-sm font-semibold text-gray-700">Amount</th>
                            <th class="col-action border border-gray-300 px-4 py-3 text-center text-sm font-semibold text-gray-700 no-print">Action</th>
                        </tr>
                    </thead>
                    <tbody id="entries-tbody"></tbody>
                </table>
            </div>
            <div class="flex flex-wrap gap-3 no-print">
                <button onclick="addEntry()"
                    class="mt-4 flex items-center gap-2 px-4 py-2 bg-emerald-600 text-white rounded-md hover:bg-emerald-700 transition-colors">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"></path>
                    </svg>
                    Add Row
                </button>
                <button onclick="showCopyModal()"
                    class="mt-4 flex items-center gap-2 px-4 py-2 bg-white text-emerald-700 border border-emerald-600 rounded-md hover:bg-emerald-50 transition-colors">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"></path>
                    </svg>
                    Copy Rows from Previous Report
                </button>
            </div>
        </div>

        <div class="border-t-2 border-gray-300 pt-4">
            <div class="flex justify-end">
                <div class="w-64">
                    <div class="flex justify-between items-center pt-2">
                        <span class="text-lg font-semibold text-gray-700">Total:</span>
                        <span class="text-2xl font-bold text-emerald-700" id="total-amount">$0.00</span>
                    </div>
                </div>
            </div>
        </div>

        <div id="editing-banner" class="hidden mt-4 mb-2 px-4 py-2 bg-yellow-50 border border-yellow-300 rounded-md text-yellow-800 text-sm font-medium no-print">
            ✏️ Editing existing report — <strong>Save Report</strong> will overwrite it, or use <strong>Save as New</strong> to create a copy.
        </div>

        <div class="mt-8 flex gap-4 no-print flex-wrap">
            <button onclick="saveReport()"
                class="flex items-center gap-2 px-6 py-3 bg-emerald-600 text-white rounded-md hover:bg-emerald-700 transition-colors font-medium">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7H5a2 2 0 00-2 2v9a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-3m-1 4l-3 3m0 0l-3-3m3 3V4"></path>
                </svg>
                Save Report
            </button>
            <button id="save-as-new-btn" onclick="saveAsNew()"
                class="hidden flex items-center gap-2 px-6 py-3 bg-orange-500 text-white rounded-md hover:bg-orange-600 transition-colors font-medium">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7v8a2 2 0 002 2h6M8 7V5a2 2 0 012-2h4.586a1 1 0 01.707.293l4.414 4.414a1 1 0 01.293.707V15a2 2 0 01-2 2h-2M8 7H6a2 2 0 00-2 2v10a2 2 0 002 2h8a2 2 0 002-2v-2"></path>
                </svg>
                Save as New
            </button>
            <button onclick="handlePrint()"
                class="flex items-center gap-2 px-6 py-3 bg-green-600 text-white rounded-md hover:bg-green-700 transition-colors font-medium">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"></path>
                </svg>
                Print / Save as PDF
            </button>
            <button onclick="showSavedReports()"
                class="flex items-center gap-2 px-6 py-3 bg-purple-600 text-white rounded-md hover:bg-purple-700 transition-colors font-medium">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"></path>
                </svg>
                View Saved Reports
            </button>
        </div>

        <div class="mt-8 pt-6 border-t border-gray-300">
            <p class="text-sm text-gray-600 mb-4">Submitted By: ___________________________ Date: ___________</p>
            <p class="text-sm text-gray-600">Client Approval: ___________________________ Date: ___________</p>
        </div>
    </div>

    <!-- Saved reports modal -->
    <div id="modal" class="fixed inset-0 bg-black bg-opacity-50 hidden items-center justify-center z-50 no-print" onclick="closeModal(event)">
        <div class="bg-white rounded-lg p-6 max-w-3xl w-full mx-4 max-h-[80vh] overflow-y-auto" onclick="event.stopPropagation()">
            <div class="flex justify-between items-center mb-4">
                <h2 class="text-2xl font-bold text-gray-800">Saved Expense Reports</h2>
                <button onclick="closeModal()" class="text-gray-600 hover:text-gray-800">
                    <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                    </svg>
                </button>
            </div>
            <div id="saved-reports-list"></div>
        </div>
    </div>

    <!-- Copy rows from a previous report -->
    <div id="copy-modal" class="fixed inset-0 bg-black bg-opacity-50 hidden items-center justify-center z-50 no-print" onclick="closeCopyModal(event)">
        <div class="bg-white rounded-lg p-6 max-w-3xl w-full mx-4 max-h-[80vh] overflow-y-auto" onclick="event.stopPropagation()">
            <div class="flex justify-between items-center mb-2">
                <h2 class="text-2xl font-bold text-gray-800">Copy Rows from a Previous Report</h2>
                <button onclick="closeCopyModal()" class="text-gray-600 hover:text-gray-800">
                    <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path>
                    </svg>
                </button>
            </div>
            <p class="text-sm text-gray-600 mb-3">
                Copies each row's category and description, and moves the dates into your current period.
                Rows marked <strong>varies</strong> come across with the amount blank so you can enter this period's figure;
                all other rows keep their amount.
            </p>
            <label class="flex items-center gap-2 text-sm text-gray-700 mb-4 cursor-pointer">
                <input type="checkbox" id="copy-clear-amounts" />
                Leave every amount blank (I will enter them all)
            </label>
            <div id="copy-reports-list"></div>
        </div>
    </div>

    <!-- Edit / delete client -->
    <div id="client-modal" class="fixed inset-0 bg-black bg-opacity-50 hidden items-center justify-center z-50 no-print" onclick="closeClientModal(event)">
        <div class="bg-white rounded-lg p-6 max-w-md w-full mx-4" onclick="event.stopPropagation()">
            <h2 class="text-xl font-bold text-gray-800 mb-4">Edit Client</h2>
            <label class="block text-sm font-medium text-gray-700 mb-2">Client name</label>
            <input type="text" id="edit-client-input" maxlength="100" onkeydown="editClientKey(event)"
                class="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            <p class="text-xs text-gray-500 mt-2">Renaming also updates this client on all of your saved timesheets and expense reports.</p>
            <p id="edit-client-error" class="hidden text-sm text-red-600 mt-2"></p>
            <div class="flex justify-between items-center mt-6">
                <button type="button" onclick="deleteClient()" class="px-4 py-2 bg-red-600 text-white text-sm rounded-md hover:bg-red-700">Delete</button>
                <div class="flex gap-2">
                    <button type="button" onclick="closeClientModal()" class="px-4 py-2 bg-gray-200 text-gray-700 text-sm rounded-md hover:bg-gray-300">Cancel</button>
                    <button type="button" onclick="saveClientEdit()" class="px-4 py-2 bg-emerald-600 text-white text-sm rounded-md hover:bg-emerald-700">Save</button>
                </div>
            </div>
        </div>
    </div>

    <script>
        const CATEGORIES = {{ categories|tojson }};
        let entryId = 0;
        let currentReportId = null;

        function addEntry(preCategory) {
            entryId++;
            const tbody = document.getElementById('entries-tbody');
            const row = document.createElement('tr');
            row.className = 'hover:bg-gray-50';
            row.id = 'entry-' + entryId;

            let catOptions = CATEGORIES.map(function(c) {
                const sel = (preCategory && preCategory === c) ? ' selected' : '';
                return '<option value="' + c + '"' + sel + '>' + c + '</option>';
            }).join('');

            row.innerHTML =
                '<td class="border border-gray-300 px-2 py-2">' +
                    '<input type="date" class="entry-date w-full px-2 py-1 border-0 focus:outline-none focus:ring-1 focus:ring-emerald-500 rounded" />' +
                '</td>' +
                '<td class="border border-gray-300 px-2 py-2">' +
                    '<select class="entry-category w-full px-2 py-1 border border-gray-200 focus:outline-none focus:ring-1 focus:ring-emerald-500 rounded bg-white text-sm">' +
                        catOptions +
                    '</select>' +
                '</td>' +
                '<td class="border border-gray-300 px-2 py-2">' +
                    '<textarea class="entry-description w-full px-2 py-1 border-0 focus:outline-none focus:ring-1 focus:ring-emerald-500 rounded resize-y min-h-[2.5rem]" placeholder="Description" rows="2"></textarea>' +
                '</td>' +
                '<td class="border border-gray-300 px-2 py-2">' +
                    '<div class="relative">' +
                        '<span class="absolute left-2 top-1/2 -translate-y-1/2 text-gray-500 text-sm">$</span>' +
                        '<input type="number" class="entry-amount w-full pl-5 px-2 py-1 border-0 focus:outline-none focus:ring-1 focus:ring-emerald-500 rounded" placeholder="0.00" step="0.01" min="0" oninput="onAmountInput(this)" />' +
                    '</div>' +
                    '<label class="no-print flex items-center gap-1 mt-1 text-xs text-gray-500 cursor-pointer" title="Tick if this amount changes each period. When rows are copied into a new report, the amount is left blank for you to fill in.">' +
                        '<input type="checkbox" class="entry-varies" /> varies' +
                    '</label>' +
                '</td>' +
                '<td class="border border-gray-300 px-2 py-2 text-center no-print">' +
                    '<button onclick="removeEntry(' + entryId + ')" class="text-red-600 hover:text-red-800 p-1">' +
                        '<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">' +
                            '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path>' +
                        '</svg>' +
                    '</button>' +
                '</td>';
            tbody.appendChild(row);
        }

        function removeEntry(id) {
            const row = document.getElementById('entry-' + id);
            if (row) { row.remove(); calculateTotal(); }
        }

        // Before printing, mirror each Description textarea into a plain block that
        // grows with its text, so nothing is clipped in the exported PDF.
        function preparePrint() {
            document.querySelectorAll('textarea.entry-description').forEach(function(ta) {
                let mirror = ta.nextElementSibling;
                if (!mirror || !mirror.classList.contains('print-desc')) {
                    mirror = document.createElement('div');
                    mirror.className = 'print-desc';
                    ta.insertAdjacentElement('afterend', mirror);
                }
                mirror.textContent = ta.value;
            });
        }
        window.addEventListener('beforeprint', preparePrint);

        // ---- Client list (per user, stored server-side) ----
        let clientList = [];
        let lastClient = '';

        async function loadClients() {
            try {
                const res = await fetch('/api/clients');
                if (res.ok) clientList = await res.json();
            } catch (e) { clientList = []; }
            renderClientOptions(document.getElementById('client').value);
        }

        function renderClientOptions(selected) {
            const sel = document.getElementById('client');
            sel.innerHTML = '';
            const addOpt = function(value, label) {
                const o = document.createElement('option');
                o.value = value;
                o.textContent = label;
                sel.appendChild(o);
            };
            addOpt('', 'Select client...');
            clientList.forEach(function(c) { addOpt(c, c); });
            // A loaded report's client stays selectable even if it is not in the list
            if (selected && clientList.indexOf(selected) === -1) addOpt(selected, selected);
            addOpt('__new__', '+ Add new client...');
            sel.value = selected || '';
            lastClient = sel.value;
            updateClientButton();
        }

        function setClient(name) { renderClientOptions(name || ''); }

        function onClientChange(sel) {
            if (sel.value === '__new__') {
                sel.value = lastClient;
                const row = document.getElementById('new-client-row');
                row.classList.remove('hidden');
                document.getElementById('new-client-input').focus();
            } else {
                lastClient = sel.value;
                updateClientButton();
            }
        }

        function clientInputKey(event) {
            if (event.key === 'Enter') { event.preventDefault(); addNewClient(); }
            else if (event.key === 'Escape') { cancelNewClient(); }
        }

        function cancelNewClient() {
            document.getElementById('new-client-input').value = '';
            document.getElementById('new-client-row').classList.add('hidden');
        }

        async function addNewClient() {
            const name = document.getElementById('new-client-input').value.trim();
            if (!name) return;
            try {
                const res = await fetch('/api/clients', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name: name })
                });
                const data = await res.json();
                if (!res.ok) { alert(data.error || 'Could not add client.'); return; }
                clientList = data.clients;
                renderClientOptions(data.name);
                cancelNewClient();
            } catch (e) { alert('Error adding client: ' + e.message); }
        }

        // ---- Edit / delete a client ----
        let editingClient = '';

        function updateClientButton() {
            document.getElementById('edit-client-btn').disabled = !document.getElementById('client').value;
        }

        function showClientError(msg) {
            const el = document.getElementById('edit-client-error');
            el.textContent = msg;
            el.classList.toggle('hidden', !msg);
        }

        function openEditClient() {
            const current = document.getElementById('client').value;
            if (!current) return;
            editingClient = current;
            const input = document.getElementById('edit-client-input');
            input.value = current;
            showClientError('');
            const modal = document.getElementById('client-modal');
            modal.classList.remove('hidden');
            modal.classList.add('flex');
            input.focus();
            input.select();
        }

        function closeClientModal(event) {
            if (!event || event.target.id === 'client-modal') {
                const modal = document.getElementById('client-modal');
                modal.classList.add('hidden');
                modal.classList.remove('flex');
            }
        }

        function editClientKey(event) {
            if (event.key === 'Enter') { event.preventDefault(); saveClientEdit(); }
            else if (event.key === 'Escape') { closeClientModal(); }
        }

        async function saveClientEdit() {
            const newName = document.getElementById('edit-client-input').value.trim();
            if (!newName) { showClientError('Client name cannot be empty.'); return; }
            if (newName === editingClient) { closeClientModal(); return; }
            try {
                const res = await fetch('/api/clients', {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name: editingClient, new_name: newName })
                });
                const data = await res.json();
                if (!res.ok) { showClientError(data.error || 'Could not update client.'); return; }
                clientList = data.clients;
                renderClientOptions(data.name);
                closeClientModal();
            } catch (e) { showClientError('Error: ' + e.message); }
        }

        async function deleteClient() {
            if (!confirm('Delete client "' + editingClient + '"?')) return;
            try {
                const res = await fetch('/api/clients', {
                    method: 'DELETE',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name: editingClient })
                });
                const data = await res.json();
                if (!res.ok) { showClientError(data.error || 'Could not delete client.'); return; }
                clientList = data.clients;
                renderClientOptions('');
                closeClientModal();
            } catch (e) { showClientError('Error: ' + e.message); }
        }

        loadClients();

        // ---- Copy rows from a previous report ----
        let copyReports = [];

        function onAmountInput(el) {
            el.classList.remove('needs-amount');
            calculateTotal();
        }

        function monthIndex(dateStr) {
            const p = dateStr.split('-');
            return parseInt(p[0], 10) * 12 + (parseInt(p[1], 10) - 1);
        }

        // Same day of the month, n months later (clamped, so Jan 31 + 1 month = Feb 28)
        function shiftMonths(dateStr, n) {
            const p = dateStr.split('-').map(Number);
            const target = new Date(p[0], p[1] - 1 + n, 1);
            const lastDay = new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate();
            target.setDate(Math.min(p[2], lastDay));
            return target.getFullYear() + '-' +
                String(target.getMonth() + 1).padStart(2, '0') + '-' +
                String(target.getDate()).padStart(2, '0');
        }

        function closeCopyModal(event) {
            if (!event || event.target.id === 'copy-modal') {
                document.getElementById('copy-modal').classList.add('hidden');
                document.getElementById('copy-modal').classList.remove('flex');
            }
        }

        async function showCopyModal() {
            try {
                const response = await fetch('/api/expenses');
                copyReports = await response.json();
                copyReports.sort(function(a, b) {
                    return (Date.parse(b.savedDate) || b.id || 0) - (Date.parse(a.savedDate) || a.id || 0);
                });
                document.getElementById('copy-clear-amounts').checked = false;

                const listDiv = document.getElementById('copy-reports-list');
                listDiv.innerHTML = '';
                if (copyReports.length === 0) {
                    const none = document.createElement('p');
                    none.className = 'text-gray-600 text-center py-8';
                    none.textContent = 'No saved reports to copy from yet.';
                    listDiv.appendChild(none);
                }
                copyReports.forEach(function(r) {
                    const card = document.createElement('div');
                    card.className = 'border border-gray-300 rounded-lg p-4 mb-3 flex justify-between items-center gap-4 hover:bg-gray-50';

                    const info = document.createElement('div');
                    if (r.title) {
                        const t = document.createElement('p');
                        t.className = 'text-xs font-semibold text-emerald-600 uppercase tracking-wide mb-1';
                        t.textContent = r.title;
                        info.appendChild(t);
                    }
                    const c = document.createElement('h3');
                    c.className = 'font-semibold text-lg text-gray-800';
                    c.textContent = r.client || '(no client)';
                    info.appendChild(c);
                    const meta = document.createElement('p');
                    meta.className = 'text-sm text-gray-600';
                    const entries = r.entries || [];
                    const variesCount = entries.filter(function(e) { return e.varies; }).length;
                    meta.textContent = r.period + '  |  ' + entries.length + ' row' + (entries.length !== 1 ? 's' : '') +
                        '  |  $' + (r.totalAmount || 0).toFixed(2) +
                        (variesCount ? '  |  ' + variesCount + ' marked varies' : '');
                    info.appendChild(meta);

                    const btn = document.createElement('button');
                    btn.className = 'px-4 py-2 bg-emerald-600 text-white text-sm rounded hover:bg-emerald-700 whitespace-nowrap';
                    btn.textContent = 'Copy rows';
                    btn.onclick = function() { copyRowsFrom(r.id); };

                    card.appendChild(info);
                    card.appendChild(btn);
                    listDiv.appendChild(card);
                });

                document.getElementById('copy-modal').classList.remove('hidden');
                document.getElementById('copy-modal').classList.add('flex');
            } catch (e) { alert('Error loading reports: ' + e.message); }
        }

        function copyRowsFrom(id) {
            const src = copyReports.find(function(x) { return x.id === id; });
            if (!src) { alert('Could not find that report.'); return; }
            const clearAll = document.getElementById('copy-clear-amounts').checked;

            // Remove untouched blank rows so copied rows do not land under empty ones
            document.querySelectorAll('#entries-tbody tr').forEach(function(row) {
                const blank = !row.querySelector('.entry-date').value &&
                              !row.querySelector('.entry-description').value.trim() &&
                              !row.querySelector('.entry-amount').value;
                if (blank) row.remove();
            });

            // Move dates by the gap between the two period start dates; if the new
            // period is not set yet, move them forward one month.
            let shift = 1;
            const newFrom = document.getElementById('period-from').value;
            if (newFrom && src.periodFrom) shift = monthIndex(newFrom) - monthIndex(src.periodFrom);

            (src.entries || []).forEach(function(entry) {
                addEntry(entry.category);
                const row = document.getElementById('entry-' + entryId);
                row.querySelector('.entry-date').value = entry.date ? shiftMonths(entry.date, shift) : '';
                row.querySelector('.entry-description').value = entry.description || '';
                const varies = !!entry.varies;
                row.querySelector('.entry-varies').checked = varies;
                const amt = row.querySelector('.entry-amount');
                if (varies || clearAll) {
                    amt.value = '';
                    amt.placeholder = 'enter';
                    amt.classList.add('needs-amount');
                } else {
                    amt.value = entry.amount || '';
                }
            });

            if (!document.getElementById('client').value && src.client) setClient(src.client);
            calculateTotal();
            closeCopyModal();
        }

        function calculateTotal() {
            let total = 0;
            document.querySelectorAll('.entry-amount').forEach(function(input) {
                total += parseFloat(input.value) || 0;
            });
            document.getElementById('total-amount').textContent = '$' + total.toFixed(2);
        }

        function updatePeriodString() {
            const fromVal = document.getElementById('period-from').value;
            const toVal = document.getElementById('period-to').value;
            let periodStr = '';
            if (fromVal && toVal) {
                const fromDate = new Date(fromVal + 'T00:00:00');
                const toDate = new Date(toVal + 'T00:00:00');
                const fmt = { month: 'short', day: 'numeric' };
                periodStr = fromDate.toLocaleDateString('en-US', fmt) + ' - ' + toDate.toLocaleDateString('en-US', fmt);
            }
            document.getElementById('period').value = periodStr;
        }

        function buildReportPayload(overrideId) {
            const title = document.getElementById('sheet-title').value.trim();
            const submittedBy = document.getElementById('submitted-by').value;
            const client = document.getElementById('client').value;
            const periodFrom = document.getElementById('period-from').value;
            const periodTo = document.getElementById('period-to').value;

            if (!submittedBy || !client || !periodFrom || !periodTo) {
                alert('Please fill in Submitted By, Client, and both Period dates before saving.');
                return null;
            }

            const fromDate = new Date(periodFrom + 'T00:00:00');
            const toDate = new Date(periodTo + 'T00:00:00');
            const fmt = { month: 'short', day: 'numeric' };
            const period = fromDate.toLocaleDateString('en-US', fmt) + ' - ' + toDate.toLocaleDateString('en-US', fmt);

            const entries = [];
            let missingAmounts = 0;
            document.querySelectorAll('#entries-tbody tr').forEach(function(row) {
                const date = row.querySelector('.entry-date').value;
                const category = row.querySelector('.entry-category').value;
                const description = row.querySelector('.entry-description').value;
                const amountInput = row.querySelector('.entry-amount');
                const amount = parseFloat(amountInput.value) || 0;
                const varies = row.querySelector('.entry-varies').checked;
                if (date || description || amount) {
                    entries.push({ date, category, description, amount, varies });
                    if ((varies || amountInput.classList.contains('needs-amount')) && !amount) missingAmounts++;
                }
            });

            if (entries.length === 0) {
                alert('Please add at least one expense entry before saving.');
                return null;
            }

            if (missingAmounts > 0 && !confirm(missingAmounts + ' row(s) still have no amount entered. Save anyway?')) {
                return null;
            }

            const totalAmount = entries.reduce(function(s, e) { return s + e.amount; }, 0);

            return {
                id: overrideId !== undefined ? overrideId : Date.now(),
                savedDate: new Date().toISOString(),
                title,
                submittedBy,
                client,
                period,
                periodFrom,
                periodTo,
                entries,
                totalAmount
            };
        }

        async function saveReport() {
            const isUpdate = currentReportId !== null;
            const report = buildReportPayload(isUpdate ? currentReportId : undefined);
            if (!report) return;

            const url = isUpdate ? '/api/expenses/' + currentReportId : '/api/expenses';
            const method = isUpdate ? 'PUT' : 'POST';

            try {
                const response = await fetch(url, {
                    method,
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(report)
                });
                if (response.ok) {
                    currentReportId = report.id;
                    alert(isUpdate ? 'Report updated successfully!' : 'Report saved successfully!');
                    updateEditingBanner();
                } else {
                    alert('Error saving report');
                }
            } catch (e) { alert('Error saving report: ' + e.message); }
        }

        async function saveAsNew() {
            const report = buildReportPayload();
            if (!report) return;
            try {
                const response = await fetch('/api/expenses', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(report)
                });
                if (response.ok) {
                    currentReportId = report.id;
                    alert('Saved as a new report!');
                    updateEditingBanner();
                } else {
                    alert('Error saving report');
                }
            } catch (e) { alert('Error saving report: ' + e.message); }
        }

        async function showSavedReports() {
            try {
                const response = await fetch('/api/expenses');
                const reports = await response.json();
                const listDiv = document.getElementById('saved-reports-list');

                // Most recently created/updated first (savedDate refreshes on every save)
                reports.sort(function(a, b) {
                    return (Date.parse(b.savedDate) || b.id || 0) - (Date.parse(a.savedDate) || a.id || 0);
                });

                if (reports.length === 0) {
                    listDiv.innerHTML = '<p class="text-gray-600 text-center py-8">No saved expense reports yet.</p>';
                } else {
                    let html = '<div class="space-y-4">';
                    reports.forEach(function(r) {
                        const savedDate = new Date(r.savedDate).toLocaleString();
                        html +=
                            '<div class="border border-gray-300 rounded-lg p-4 hover:bg-gray-50">' +
                                '<div class="flex justify-between items-start mb-2">' +
                                    '<div>' +
                                        (r.title ? '<p class="text-xs font-semibold text-emerald-600 uppercase tracking-wide mb-1">' + r.title + '</p>' : '') +
                                        '<h3 class="font-semibold text-lg text-gray-800">' + r.client + '</h3>' +
                                        '<p class="text-sm text-gray-600">Period: ' + r.period + '</p>' +
                                        '<p class="text-xs text-gray-500 mt-1">Saved: ' + savedDate + '</p>' +
                                    '</div>' +
                                    '<div class="text-right">' +
                                        '<p class="text-lg font-bold text-emerald-700">$' + r.totalAmount.toFixed(2) + '</p>' +
                                        '<p class="text-sm text-gray-500">' + r.entries.length + ' item' + (r.entries.length !== 1 ? 's' : '') + '</p>' +
                                    '</div>' +
                                '</div>' +
                                '<div class="flex gap-2 mt-3">' +
                                    '<button onclick="loadReport(' + r.id + ')" class="px-3 py-1 bg-emerald-600 text-white text-sm rounded hover:bg-emerald-700">Load</button>' +
                                    '<button onclick="deleteReport(' + r.id + ')" class="px-3 py-1 bg-red-600 text-white text-sm rounded hover:bg-red-700">Delete</button>' +
                                '</div>' +
                            '</div>';
                    });
                    html += '</div>';
                    listDiv.innerHTML = html;
                }

                document.getElementById('modal').classList.remove('hidden');
                document.getElementById('modal').classList.add('flex');
            } catch (e) { alert('Error loading reports: ' + e.message); }
        }

        async function loadReport(id) {
            try {
                const response = await fetch('/api/expenses');
                const reports = await response.json();
                const r = reports.find(function(x) { return x.id === id; });
                if (!r) { alert('Could not find that report.'); return; }

                document.getElementById('sheet-title').value = r.title || '';
                document.getElementById('submitted-by').value = r.submittedBy;
                setClient(r.client);
                if (r.periodFrom && r.periodTo) {
                    document.getElementById('period-from').value = r.periodFrom;
                    document.getElementById('period-to').value = r.periodTo;
                }
                updatePeriodString();

                document.getElementById('entries-tbody').innerHTML = '';
                entryId = 0;

                r.entries.forEach(function(entry) {
                    addEntry(entry.category);
                    const row = document.getElementById('entry-' + entryId);
                    row.querySelector('.entry-date').value = entry.date;
                    row.querySelector('.entry-description').value = entry.description;
                    row.querySelector('.entry-amount').value = entry.amount;
                    row.querySelector('.entry-varies').checked = !!entry.varies;
                });

                currentReportId = r.id;
                calculateTotal();
                updateEditingBanner();
                closeModal();
            } catch (e) { alert('Error loading report: ' + e.message); }
        }

        async function deleteReport(id) {
            if (confirm('Are you sure you want to delete this expense report?')) {
                try {
                    const response = await fetch('/api/expenses/' + id, { method: 'DELETE' });
                    if (response.ok) { showSavedReports(); }
                    else { alert('Error deleting report'); }
                } catch (e) { alert('Error deleting report: ' + e.message); }
            }
        }

        function closeModal(event) {
            if (!event || event.target.id === 'modal') {
                document.getElementById('modal').classList.add('hidden');
                document.getElementById('modal').classList.remove('flex');
            }
        }

        function updateEditingBanner() {
            const banner = document.getElementById('editing-banner');
            const saveAsNewBtn = document.getElementById('save-as-new-btn');
            if (currentReportId !== null) {
                banner.classList.remove('hidden');
                saveAsNewBtn.classList.remove('hidden');
            } else {
                banner.classList.add('hidden');
                saveAsNewBtn.classList.add('hidden');
            }
        }

        function handlePrint() {
            const title = document.getElementById('sheet-title').value.trim();
            const client = document.getElementById('client').value.trim();
            const periodFrom = document.getElementById('period-from').value;
            const periodTo = document.getElementById('period-to').value;
            const originalTitle = document.title;

            const parts = [];
            if (title) parts.push(title);
            if (client) parts.push(client);
            if (periodFrom) parts.push(periodFrom);
            if (periodTo && periodTo !== periodFrom) parts.push(periodTo);
            if (parts.length > 0) {
                document.title = parts.join('_').replace(/[^a-zA-Z0-9_.\\-]/g, '_');
            }

            setTimeout(function() {
                window.print();
                document.title = originalTitle;
            }, 100);
        }

        addEntry();
    </script>
</body>
</html>
"""

# --- Helper: PIN utilities ---

def _get_user_doc(username):
    """Return the user document from the users collection, or None."""
    return users_collection.find_one({'username': username}, {'_id': 0})

def _hash_pin(pin):
    return bcrypt.hashpw(pin.encode(), bcrypt.gensalt()).decode()

def _check_pin(pin, hashed):
    return bcrypt.checkpw(pin.encode(), hashed.encode())

def _validate_pin_input(pin):
    """Return error string or None if valid."""
    if not pin or not pin.isdigit() or len(pin) != 4:
        return 'PIN must be exactly 4 digits.'
    return None


# --- Routes ---

@app.route('/')
def index():
    return render_template_string(USER_SELECTION_TEMPLATE)

@app.route('/select-user', methods=['POST'])
def select_user():
    user = request.form.get('user')
    valid_users = ['Matthew Vargas', 'Joan', 'Sophia Cohen', 'Lauren Bullitt', 'Sophia vanGroningen']
    if user not in valid_users:
        return redirect(url_for('index'))

    if user in PIN_PROTECTED_USERS:
        # Store the intended user in session temporarily (not fully logged in yet)
        session['pending_user'] = user
        session.pop('user', None)

        user_doc = _get_user_doc(user)
        if user_doc and user_doc.get('pin_hash'):
            # PIN already set — go to entry screen
            return redirect(url_for('pin_entry', username=user))
        else:
            # No PIN yet — go to setup screen
            return redirect(url_for('pin_set', username=user))

    # Non-protected users go straight in
    session['user'] = user
    return redirect(url_for('timesheet'))


# PIN setup (first time)
@app.route('/pin/<username>/set', methods=['GET'])
def pin_set(username):
    if username not in PIN_PROTECTED_USERS:
        return redirect(url_for('index'))
    if session.get('pending_user') != username:
        return redirect(url_for('index'))
    return render_template_string(PIN_SET_TEMPLATE, username=username, error=None)

@app.route('/pin/<username>/set', methods=['POST'])
def pin_set_post(username):
    if username not in PIN_PROTECTED_USERS:
        return redirect(url_for('index'))
    if session.get('pending_user') != username:
        return redirect(url_for('index'))

    pin = request.form.get('pin', '')
    pin_confirm = request.form.get('pin_confirm', '')

    err = _validate_pin_input(pin)
    if err:
        return render_template_string(PIN_SET_TEMPLATE, username=username, error=err)
    if pin != pin_confirm:
        return render_template_string(PIN_SET_TEMPLATE, username=username, error='PINs do not match. Please try again.')

    pin_hash = _hash_pin(pin)
    users_collection.update_one(
        {'username': username},
        {'$set': {'username': username, 'pin_hash': pin_hash}},
        upsert=True
    )

    session.pop('pending_user', None)
    session['user'] = username
    return redirect(url_for('timesheet'))


# PIN entry (subsequent logins)
@app.route('/pin/<username>/verify', methods=['GET'])
def pin_entry(username):
    if username not in PIN_PROTECTED_USERS:
        return redirect(url_for('index'))
    # Allow direct navigation from the reset page's "log in instead" link
    if session.get('pending_user') != username:
        session['pending_user'] = username
        session.pop('user', None)
    return render_template_string(PIN_ENTRY_TEMPLATE, username=username, error=None)

@app.route('/pin/<username>/verify', methods=['POST'])
def pin_verify(username):
    if username not in PIN_PROTECTED_USERS:
        return redirect(url_for('index'))
    if session.get('pending_user') != username:
        return redirect(url_for('index'))

    pin = request.form.get('pin', '')
    user_doc = _get_user_doc(username)

    if not user_doc or not user_doc.get('pin_hash'):
        return redirect(url_for('pin_set', username=username))

    if not _check_pin(pin, user_doc['pin_hash']):
        return render_template_string(PIN_ENTRY_TEMPLATE, username=username, error='Incorrect PIN. Please try again.')

    session.pop('pending_user', None)
    session['user'] = username
    return redirect(url_for('timesheet'))


# PIN reset (forgot PIN — no auth required, by design)
@app.route('/pin/<username>/reset', methods=['GET'])
def pin_reset(username):
    if username not in PIN_PROTECTED_USERS:
        return redirect(url_for('index'))
    return render_template_string(PIN_RESET_TEMPLATE, username=username, error=None, show_login_link=False)

@app.route('/pin/<username>/reset', methods=['POST'])
def pin_reset_post(username):
    if username not in PIN_PROTECTED_USERS:
        return redirect(url_for('index'))

    pin = request.form.get('pin', '')
    pin_confirm = request.form.get('pin_confirm', '')

    err = _validate_pin_input(pin)
    if err:
        return render_template_string(PIN_RESET_TEMPLATE, username=username, error=err, show_login_link=False)
    if pin != pin_confirm:
        return render_template_string(PIN_RESET_TEMPLATE, username=username, error='PINs do not match. Please try again.', show_login_link=False)

    # Check if the new PIN is the same as the current one — don't overwrite if so
    user_doc = _get_user_doc(username)
    if user_doc and user_doc.get('pin_hash') and _check_pin(pin, user_doc['pin_hash']):
        return render_template_string(
            PIN_RESET_TEMPLATE,
            username=username,
            error='That\'s the same as your current PIN. Please choose a different one, or log in with your existing PIN.',
            show_login_link=True
        )

    # New PIN is different — save it
    pin_hash = _hash_pin(pin)
    users_collection.update_one(
        {'username': username},
        {'$set': {'username': username, 'pin_hash': pin_hash}},
        upsert=True
    )

    # Set pending_user so they land on the verify screen after reset
    session['pending_user'] = username
    session.pop('user', None)
    return redirect(url_for('pin_entry', username=username))


@app.route('/switch-user')
def switch_user():
    session.pop('user', None)
    session.pop('pending_user', None)
    return redirect(url_for('index'))

@app.route('/timesheet')
def timesheet():
    if 'user' not in session:
        return redirect(url_for('index'))
    return render_template_string(TIMESHEET_TEMPLATE, current_user=session['user'])

@app.route('/api/timesheets', methods=['GET'])
def get_timesheets():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401

    user = session['user']
    docs = list(timesheets_collection.find({'user': user}, {'_id': 0}))
    return jsonify(docs)

@app.route('/api/timesheets', methods=['POST'])
def save_timesheet_route():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401

    user = session['user']
    timesheet = request.json
    timesheet['user'] = user
    timesheet.pop('_id', None)
    timesheets_collection.insert_one(timesheet)
    return jsonify({'success': True})

@app.route('/api/timesheets/<int:timesheet_id>', methods=['PUT'])
def update_timesheet(timesheet_id):
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401

    user = session['user']
    timesheet = request.json
    timesheet['user'] = user
    timesheet.pop('_id', None)

    result = timesheets_collection.replace_one(
        {'id': timesheet_id, 'user': user},
        timesheet
    )

    if result.matched_count == 0:
        return jsonify({'error': 'Timesheet not found'}), 404

    return jsonify({'success': True})

@app.route('/api/timesheets/<int:timesheet_id>', methods=['DELETE'])
def delete_timesheet(timesheet_id):
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401

    user = session['user']
    timesheets_collection.delete_one({'id': timesheet_id, 'user': user})
    return jsonify({'success': True})

@app.route('/admin/import', methods=['POST'])
def import_data():
    """
    One-time import of JSON data into MongoDB.
    POST the contents of your exported timesheets_export.json as the request body.
    Safe to run multiple times — skips any timesheet whose ID already exists in MongoDB.

    Example curl command:
        curl -X POST http://localhost:5000/admin/import \
             -H "Content-Type: application/json" \
             -d @timesheets_export.json
    """
    try:
        data = request.json
        if not data or not isinstance(data, dict):
            return jsonify({'error': 'Invalid JSON — expected an object with user keys e.g. {"Matthew": [...], "Joan": [...]}'}), 400

        inserted = 0
        skipped = 0

        for user, timesheets in data.items():
            if not isinstance(timesheets, list):
                continue
            for timesheet in timesheets:
                timesheet_id = timesheet.get('id')
                if timesheet_id is None:
                    skipped += 1
                    continue
                # Skip if already exists in MongoDB
                if timesheets_collection.find_one({'id': timesheet_id}):
                    skipped += 1
                    continue
                doc = dict(timesheet)
                doc['user'] = user
                # Remove MongoDB's _id if somehow present
                doc.pop('_id', None)
                timesheets_collection.insert_one(doc)
                inserted += 1

        return jsonify({
            'success': True,
            'inserted': inserted,
            'skipped': skipped,
            'message': f'Import complete. {inserted} timesheets inserted, {skipped} skipped (already existed or missing ID).'
        })

    except Exception as e:
        return jsonify({'error': f'Import failed: {e}'}), 500


@app.route('/admin/rename-user', methods=['POST'])
def rename_user():
    """
    One-time migration: renames all timesheets with user='Matthew' to user='Matthew Vargas'.

    Run once from PowerShell:
        Invoke-RestMethod -Uri http://localhost:5000/admin/rename-user -Method POST

    Or with curl:
        curl -X POST http://localhost:5000/admin/rename-user
    """
    result = timesheets_collection.update_many(
        {'user': 'Matthew'},
        {'$set': {'user': 'Matthew Vargas'}}
    )
    return jsonify({
        'success': True,
        'matched': result.matched_count,
        'modified': result.modified_count,
        'message': f'Renamed {result.modified_count} timesheet(s) from "Matthew" to "Matthew Vargas".'
    })


def _client_names(user):
    """All client names for one user: their saved clients plus any already used on
    their timesheets or expense reports. De-duplicated ignoring case, sorted A-Z."""
    seen = {}
    sources = [
        clients_collection.distinct('name', {'user': user}),
        timesheets_collection.distinct('client', {'user': user}),
        expenses_collection.distinct('client', {'user': user}),
    ]
    for names in sources:
        for n in names:
            if isinstance(n, str) and n.strip():
                seen.setdefault(n.strip().lower(), n.strip())
    return sorted(seen.values(), key=lambda s: s.lower())

@app.route('/api/clients', methods=['GET'])
def get_clients():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    return jsonify(_client_names(session['user']))

@app.route('/api/clients', methods=['POST'])
def add_client():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    user = session['user']
    data = request.get_json(silent=True) or {}
    name = ' '.join(str(data.get('name', '')).split())
    if not name:
        return jsonify({'error': 'Client name is required.'}), 400
    if len(name) > 100:
        return jsonify({'error': 'Client name must be 100 characters or fewer.'}), 400

    existing = _client_names(user)
    match = next((c for c in existing if c.lower() == name.lower()), None)
    if match is None:
        clients_collection.insert_one({'user': user, 'name': name})
        existing = _client_names(user)
        match = next(c for c in existing if c.lower() == name.lower())
    return jsonify({'clients': existing, 'name': match})

def _variants(collection, field, user, key):
    """Exact stored spellings of one client (they can differ by letter case or outer spaces)."""
    return [v for v in collection.distinct(field, {'user': user})
            if isinstance(v, str) and v.strip().lower() == key]

@app.route('/api/clients', methods=['PUT'])
def rename_client():
    """Rename a client everywhere for this user: the client list, saved timesheets and
    saved expense reports (client names are stored as text on each of those)."""
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    user = session['user']
    data = request.get_json(silent=True) or {}
    old = ' '.join(str(data.get('name', '')).split())
    new = ' '.join(str(data.get('new_name', '')).split())
    if not old or not new:
        return jsonify({'error': 'Client name is required.'}), 400
    if len(new) > 100:
        return jsonify({'error': 'Client name must be 100 characters or fewer.'}), 400

    existing = _client_names(user)
    current = next((c for c in existing if c.lower() == old.lower()), None)
    if current is None:
        return jsonify({'error': 'Client not found.'}), 404
    clash = next((c for c in existing if c.lower() == new.lower() and c.lower() != current.lower()), None)
    if clash:
        return jsonify({'error': 'A client named "' + clash + '" already exists.'}), 409

    key = current.lower()
    ts_names = _variants(timesheets_collection, 'client', user, key)
    ex_names = _variants(expenses_collection, 'client', user, key)
    cl_names = _variants(clients_collection, 'name', user, key)
    ts = timesheets_collection.update_many({'user': user, 'client': {'$in': ts_names}}, {'$set': {'client': new}})
    ex = expenses_collection.update_many({'user': user, 'client': {'$in': ex_names}}, {'$set': {'client': new}})
    clients_collection.delete_many({'user': user, 'name': {'$in': cl_names}})
    clients_collection.insert_one({'user': user, 'name': new})
    return jsonify({
        'clients': _client_names(user),
        'name': new,
        'updated_timesheets': ts.modified_count,
        'updated_reports': ex.modified_count,
    })

@app.route('/api/clients', methods=['DELETE'])
def delete_client():
    """Delete a client from this user's list. Refused if any saved timesheet or expense
    report still uses it, so saved history never points at a client that is gone."""
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    user = session['user']
    data = request.get_json(silent=True) or {}
    name = ' '.join(str(data.get('name', '')).split())
    existing = _client_names(user)
    current = next((c for c in existing if c.lower() == name.lower()), None)
    if not name or current is None:
        return jsonify({'error': 'Client not found.'}), 404

    key = current.lower()
    used_ts = timesheets_collection.count_documents(
        {'user': user, 'client': {'$in': _variants(timesheets_collection, 'client', user, key)}})
    used_ex = expenses_collection.count_documents(
        {'user': user, 'client': {'$in': _variants(expenses_collection, 'client', user, key)}})
    if used_ts or used_ex:
        parts = []
        if used_ts:
            parts.append(str(used_ts) + ' saved timesheet' + ('' if used_ts == 1 else 's'))
        if used_ex:
            parts.append(str(used_ex) + ' expense report' + ('' if used_ex == 1 else 's'))
        return jsonify({'error': '"' + current + '" is used on ' + ' and '.join(parts) +
                        ', so it cannot be deleted. Rename it instead, or delete those first.'}), 409

    clients_collection.delete_many({'user': user, 'name': {'$in': _variants(clients_collection, 'name', user, key)}})
    return jsonify({'clients': _client_names(user)})

@app.route('/expenses')
def expenses():
    if 'user' not in session:
        return redirect(url_for('index'))
    return render_template_string(EXPENSE_TEMPLATE, current_user=session['user'], categories=EXPENSE_CATEGORIES)

@app.route('/api/expenses', methods=['GET'])
def get_expenses():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    docs = list(expenses_collection.find({'user': session['user']}, {'_id': 0}))
    return jsonify(docs)

@app.route('/api/expenses', methods=['POST'])
def save_expense_route():
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    report = request.json
    report['user'] = session['user']
    report.pop('_id', None)
    expenses_collection.insert_one(report)
    return jsonify({'success': True})

@app.route('/api/expenses/<int:report_id>', methods=['PUT'])
def update_expense(report_id):
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    report = request.json
    report['user'] = session['user']
    report.pop('_id', None)
    result = expenses_collection.replace_one(
        {'id': report_id, 'user': session['user']},
        report
    )
    if result.matched_count == 0:
        return jsonify({'error': 'Report not found'}), 404
    return jsonify({'success': True})

@app.route('/api/expenses/<int:report_id>', methods=['DELETE'])
def delete_expense(report_id):
    if 'user' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    expenses_collection.delete_one({'id': report_id, 'user': session['user']})
    return jsonify({'success': True})


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
