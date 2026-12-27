import {
  CanActivate,
  createParamDecorator,
  ExecutionContext,
  ForbiddenException,
  Injectable,
  UnauthorizedException,
} from '@nestjs/common';
import type { Request } from 'express';
import { AuthService, type Account } from './auth.service';

export const COOKIE = 'session';
type WithUser = Request & { user?: Account };

export function tokenOf(request: Request): string {
  const pair = (request.headers.cookie ?? '').split(/;\s*/).find((c) => c.startsWith(`${COOKIE}=`));
  return pair ? pair.slice(COOKIE.length + 1) : '';
}

/** Put @UseGuards(AuthGuard) on every controller or route that needs an account. */
@Injectable()
export class AuthGuard implements CanActivate {
  constructor(private readonly auth: AuthService) {}

  async canActivate(context: ExecutionContext): Promise<boolean> {
    const request = context.switchToHttp().getRequest<WithUser>();
    const user = await this.auth.whoIs(tokenOf(request));
    if (!user) throw new UnauthorizedException('Log in first.');
    request.user = user;
    return true;
  }
}

/** Behind AuthGuard: @UseGuards(AuthGuard, AdminGuard). The role comes from the database, never from the visitor. */
@Injectable()
export class AdminGuard implements CanActivate {
  canActivate(context: ExecutionContext): boolean {
    if (context.switchToHttp().getRequest<WithUser>().user?.role !== 'admin') {
      throw new ForbiddenException('Only for admins.');
    }
    return true;
  }
}

/** Who is logged in, in a route behind the guard: `mine(@CurrentUser() user: Account)`. */
export const CurrentUser = createParamDecorator(
  (_: unknown, context: ExecutionContext) => context.switchToHttp().getRequest<WithUser>().user,
);
