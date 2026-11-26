from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import Group, Permission
from django.db.models import Q, Count

from hms_core.models import CustomUser, AuditLog
from hms_core.forms import StaffUserEditForm, RoleGroupCreateForm, StaffUserCreateForm


def is_admin_check(user):
    return user.is_authenticated and (user.is_superuser or user.is_admin_or_executive)


@login_required
@user_passes_test(is_admin_check, login_url='dashboard')
def staff_user_list(request):
    q = request.GET.get('q', '').strip()
    role_filter = request.GET.get('role', '').strip()
    users = CustomUser.objects.all().prefetch_related('groups').order_by('-date_joined')

    if q:
        users = users.filter(
            Q(username__icontains=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(employee_id__icontains=q) |
            Q(department__icontains=q) |
            Q(phone_number__icontains=q)
        )

    if role_filter:
        users = users.filter(groups__name=role_filter)

    roles = Group.objects.annotate(user_count=Count('user'))

    context = {
        'users': users,
        'roles': roles,
        'q': q,
        'role_filter': role_filter,
        'total_users': CustomUser.objects.count(),
        'staff_count': CustomUser.objects.filter(is_staff=True).count(),
        'patient_users_count': CustomUser.objects.filter(groups__name="Patient / Portal User").count(),
    }
    return render(request, 'hms/admin_users.html', context)


@login_required
@user_passes_test(is_admin_check, login_url='dashboard')
def staff_user_edit(request, user_id):
    target_user = get_object_or_404(CustomUser, id=user_id)
    current_group = target_user.groups.first()

    if request.method == 'POST':
        form = StaffUserEditForm(request.POST, instance=target_user)
        if form.is_valid():
            updated_user = form.save()
            new_group = form.cleaned_data.get('role_group')
            
            # Reassign role group
            updated_user.groups.clear()
            if new_group:
                updated_user.groups.add(new_group)

            AuditLog.objects.create(
                user=request.user,
                action="USER_ROLE_UPGRADE",
                resource_type="CustomUser",
                resource_id=target_user.username,
                details=f"Updated profile/role for {target_user.username} to '{new_group.name if new_group else 'None'}'"
            )

            messages.success(request, f"User '{target_user.username}' successfully updated. Role assigned: {new_group.name if new_group else 'Staff'}.")
            return redirect('staff_user_list')
    else:
        form = StaffUserEditForm(instance=target_user, initial={'role_group': current_group})

    return render(request, 'hms/admin_user_edit.html', {'form': form, 'target_user': target_user, 'current_group': current_group})


@login_required
@user_passes_test(is_admin_check, login_url='dashboard')
def role_group_manage(request):
    groups = Group.objects.annotate(member_count=Count('user')).order_by('name')

    if request.method == 'POST':
        form = RoleGroupCreateForm(request.POST)
        if form.is_valid():
            name = form.cleaned_data['name']
            perms = form.cleaned_data['permissions']
            grp, created = Group.objects.get_or_create(name=name)
            if perms:
                grp.permissions.set(perms)
            messages.success(request, f"Role Group '{name}' created with {len(perms)} model permissions.")
            return redirect('role_group_manage')
    else:
        form = RoleGroupCreateForm()

    return render(request, 'hms/admin_roles.html', {'groups': groups, 'form': form})


@login_required
@user_passes_test(is_admin_check, login_url='dashboard')
def staff_user_create(request):
    if request.method == 'POST':
        form = StaffUserCreateForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            if CustomUser.objects.filter(username=username).exists():
                messages.error(request, f"Username '{username}' already exists.")
                return render(request, 'hms/admin_user_create.html', {'form': form})

            user = CustomUser.objects.create_user(
                username=username,
                password=form.cleaned_data['password'],
                first_name=form.cleaned_data['first_name'],
                last_name=form.cleaned_data['last_name'],
                email=form.cleaned_data['email'],
                phone_number=form.cleaned_data['phone_number'],
                department=form.cleaned_data['department'],
                designation=form.cleaned_data['designation'],
                employee_id=form.cleaned_data['employee_id'],
                license_number=form.cleaned_data.get('license_number', ''),
                is_staff=form.cleaned_data.get('is_staff', True),
                is_staff_active=True
            )
            role_group = form.cleaned_data['role_group']
            user.groups.add(role_group)

            AuditLog.objects.create(
                user=request.user,
                action="USER_PROVISIONED",
                resource_type="CustomUser",
                resource_id=user.username,
                details=f"Admin created user {user.username} with role {role_group.name}"
            )
            messages.success(request, f"New staff user '{user.username}' created and assigned to '{role_group.name}'.")
            return redirect('staff_user_list')
    else:
        form = StaffUserCreateForm()

    return render(request, 'hms/admin_user_create.html', {'form': form})


@login_required
@user_passes_test(is_admin_check, login_url='dashboard')
def staff_user_toggle_active(request, user_id):
    target = get_object_or_404(CustomUser, id=user_id)
    if target == request.user:
        messages.error(request, "You cannot deactivate your own active administrator account.")
        return redirect('staff_user_list')

    target.is_staff_active = not target.is_staff_active
    target.is_active = target.is_staff_active
    target.save(update_fields=['is_staff_active', 'is_active'])

    status_str = "activated" if target.is_staff_active else "deactivated"
    messages.info(request, f"User account '{target.username}' has been {status_str}.")
    return redirect('staff_user_list')


@login_required
@user_passes_test(is_admin_check, login_url='dashboard')
def staff_user_delete(request, user_id):
    target = get_object_or_404(CustomUser, id=user_id)
    if target == request.user:
        messages.error(request, "You cannot delete your own account.")
        return redirect('staff_user_list')

    if request.method == 'POST':
        uname = target.username
        target.delete()
        messages.warning(request, f"User '{uname}' has been deleted.")
        return redirect('staff_user_list')

    return render(request, 'hms/admin_user_confirm_delete.html', {'target_user': target})

