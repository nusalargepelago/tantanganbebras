import type { RouteRecordRaw } from 'vue-router'

export const insightsRoutes: RouteRecordRaw[] = [
  {
    path: '/insights',
    name: 'InsightsList',
    component: () => import('./views/InsightsListPage.vue'),
    meta: {
      requiresAuth: true,
      requiresStaff: true,
      requiresInsightsAccess: true,
      allowTeacher: true,
      title: 'Insights',
      description: 'Per-question analytics from student interaction telemetry.',
    },
  },
  {
    path: '/insights/events',
    name: 'EventInsightList',
    component: () => import('./views/EventsListPage.vue'),
    meta: {
      requiresAuth: true,
      requiresStaff: true,
      requiresInsightsAccess: true,
      allowTeacher: true,
      title: 'Event Insights',
      description: 'Per-event analytics from student interaction telemetry.',
    },
  },
  {
    path: '/insights/events/:name',
    name: 'EventInsightDetail',
    component: () => import('./views/EventDetailPage.vue'),
    meta: {
      requiresAuth: true,
      requiresStaff: true,
      requiresInsightsAccess: true,
      allowTeacher: true,
      title: 'Event Insight',
      description: 'Detailed cognitive-load metrics for one event.',
    },
  },
  {
    path: '/insights/students',
    name: 'StudentInsightList',
    component: () => import('./views/StudentsListPage.vue'),
    meta: {
      requiresAuth: true,
      requiresStaff: true,
      requiresInsightsAccess: true,
      allowTeacher: true,
      title: 'Student Insights',
      description: 'Per-student cognitive-load analytics (staff & teachers only).',
    },
  },
  {
    path: '/insights/students/:userId',
    name: 'StudentInsightDetail',
    component: () => import('./views/StudentDetailPage.vue'),
    meta: {
      requiresAuth: true,
      requiresStaff: true,
      requiresInsightsAccess: true,
      allowTeacher: true,
      title: 'Student Insight',
      description: 'Detailed cognitive-load metrics for one student.',
    },
  },
  {
    path: '/insights/:name',
    name: 'InsightDetail',
    component: () => import('./views/InsightDetailPage.vue'),
    meta: {
      requiresAuth: true,
      requiresStaff: true,
      requiresInsightsAccess: true,
      allowTeacher: true,
      title: 'Question Insight',
      description: 'Detailed cognitive-load metrics for one question.',
    },
  },
]
