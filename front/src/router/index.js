import { createRouter, createWebHistory } from 'vue-router'
import Login from '../views/Login.vue'
import BookingsList from '../views/BookingsList.vue'
import BookingsTable from '../views/BookingsTable.vue'
import CafesManagement from '../views/CafesManagement.vue'
import UsersManagement from '../views/UsersManagement.vue'
import CalendarView from '../views/CalendarView.vue'
import PublicCalendar from '../views/PublicCalendar.vue'
import SettingsView from '../views/SettingsView.vue'
import OrganizationSettingsView from '../views/OrganizationSettingsView.vue'

const router = createRouter({
    history: createWebHistory(),
    routes: [
        {
            path: '/',
            redirect: '/bookings'
        },
        {
            path: '/login',
            name: 'login',
            component: Login
        },
        {
            path: '/bookings',
            name: 'bookings',
            component: BookingsList,
            meta: { requiresAuth: true }
        },
        {
            path: '/bookings-table',
            name: 'bookings-table',
            component: BookingsTable,
            meta: { requiresAuth: true }
        },
        {
            path: '/bookingsTableView',
            redirect: '/bookings-table'
        },
        {
            path: '/calendar',
            name: 'calendar',
            component: CalendarView,
            meta: { requiresAuth: true }
        },
        {
            path: '/cafes',
            name: 'cafes',
            component: CafesManagement,
            meta: { requiresAuth: true, requiresSuperAdmin: true }
        },
        {
            path: '/cafes/:id/settings',
            name: 'organization-settings',
            component: OrganizationSettingsView,
            meta: { requiresAuth: true, requiresCafeAdminOrSuperAdmin: true }
        },
        {
            path: '/users',
            name: 'users',
            component: UsersManagement,
            meta: { requiresAuth: true, requiresSuperAdmin: true }
        },
        {
            path: '/settings',
            name: 'settings',
            component: SettingsView,
            meta: { requiresAuth: true, requiresSuperAdmin: true }
        },
        {
            path: '/calendar/:slug',
            name: 'public-calendar',
            component: PublicCalendar
        }
    ]
})

// Навигационный guard для проверки аутентификации
router.beforeEach((to, from, next) => {
    const token = localStorage.getItem('access')
    const userRole = localStorage.getItem('userRole')

    if (to.matched.some(record => record.meta.requiresAuth)) {
        if (!token) {
            next('/login')
            return
        }

        // Проверка на суперадмина для защищенных маршрутов
        if (to.matched.some(record => record.meta.requiresSuperAdmin)) {
            if (userRole !== 'superadmin') {
                next('/bookings')
                return
            }
        }

        // Проверка на суперадмина или администратора (менеджера) заведения
        if (to.matched.some(record => record.meta.requiresCafeAdminOrSuperAdmin)) {
            if (userRole !== 'superadmin' && userRole !== 'admin') {
                next('/bookings')
                return
            }
        }
    }

    next()
})

export default router
