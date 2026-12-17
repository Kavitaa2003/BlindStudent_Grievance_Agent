import { createApi, fetchBaseQuery } from "@reduxjs/toolkit/query/react";
import { logout } from "../redux/authSlice";

const baseQuery = fetchBaseQuery({
  baseUrl: "/api",
  prepareHeaders: (headers) => {
    const token = localStorage.getItem("token");
    if (token) headers.set("Authorization", `Bearer ${token}`);
    return headers;
  },
});

const authenticatedBaseQuery = async (args, apiContext, extraOptions) => {
  const result = await baseQuery(args, apiContext, extraOptions);
  if (result.error?.status === 401) apiContext.dispatch(logout());
  return result;
};

export const api = createApi({
  reducerPath: "api",
  baseQuery: authenticatedBaseQuery,
  tagTypes: ["Grievance", "Notification"],
  endpoints: (builder) => ({
    register: builder.mutation({
      query: (body) => ({ url: "/auth/register", method: "POST", body }),
    }),
    login: builder.mutation({
      query: (body) => ({ url: "/auth/login", method: "POST", body }),
    }),
    sendAgentMessage: builder.mutation({
      query: (body) => ({ url: "/agent/chat", method: "POST", body }),
      invalidatesTags: ["Grievance", "Notification"],
    }),
    getGrievances: builder.query({
      query: () => "/grievances",
      providesTags: ["Grievance"],
    }),
    getGrievance: builder.query({
      query: (id) => `/grievances/${id}`,
      providesTags: ["Grievance"],
    }),
    getNotifications: builder.query({
      query: () => "/notifications",
      providesTags: ["Notification"],
    }),
    markNotificationRead: builder.mutation({
      query: (id) => ({ url: `/notifications/${id}/read`, method: "PUT" }),
      invalidatesTags: ["Notification"],
    }),
    getOfficers: builder.query({
      query: () => "/grievances/officers",
    }),
    approveGrievance: builder.mutation({
      query: ({ id, officer_id }) => ({ url: `/grievances/${id}/approve`, method: "POST", body: { officer_id } }),
      invalidatesTags: ["Grievance"],
    }),
    rejectGrievance: builder.mutation({
      query: ({ id, reason }) => ({ url: `/grievances/${id}/reject`, method: "POST", body: { reason } }),
      invalidatesTags: ["Grievance"],
    }),
    updateGrievance: builder.mutation({
      query: ({ id, ...body }) => ({ url: `/grievances/${id}`, method: "PUT", body }),
      invalidatesTags: ["Grievance"],
    }),
  }),
});

export const {
  useRegisterMutation,
  useLoginMutation,
  useSendAgentMessageMutation,
  useGetGrievancesQuery,
  useGetGrievanceQuery,
  useGetNotificationsQuery,
  useMarkNotificationReadMutation,
  useGetOfficersQuery,
  useApproveGrievanceMutation,
  useRejectGrievanceMutation,
  useUpdateGrievanceMutation,
} = api;
