import { Body, Controller, Get, HttpCode, Post, Req, Res, UseGuards } from '@nestjs/common';
import { SkipThrottle, Throttle } from '@nestjs/throttler';
import type { Request, Response } from 'express';
import { AuthGuard, COOKIE, CurrentUser, tokenOf } from './auth.guard';
import { AuthService, STAYS, type Account } from './auth.service';
import { LoginDto } from './dto/login.dto';
import { RegisterDto } from './dto/register.dto';

const options = () => ({
  httpOnly: true, // no script in the browser can read it
  sameSite: 'lax' as const, // another site can't send it along with a form
  secure: process.env.NODE_ENV === 'production', // only over https, once it is online
  path: '/',
});

@Controller('auth')
export class AuthController {
  constructor(private readonly auth: AuthService) {}

  @Throttle({ default: { limit: 60, ttl: 60_000 } })
  @Post('register')
  async register(@Body() dto: RegisterDto, @Res({ passthrough: true }) response: Response): Promise<Account> {
    const { user, token } = await this.auth.register(dto);
    response.cookie(COOKIE, token, { ...options(), maxAge: STAYS });
    return user;
  }

  @Throttle({ default: { limit: 60, ttl: 60_000 } })
  @Post('login')
  @HttpCode(200)
  async login(@Body() dto: LoginDto, @Res({ passthrough: true }) response: Response): Promise<Account> {
    const { user, token } = await this.auth.login(dto);
    response.cookie(COOKIE, token, { ...options(), maxAge: STAYS });
    return user;
  }

  @SkipThrottle() // the site asks for all its visitors from one address
  @Post('logout')
  @HttpCode(204)
  async logout(@Req() request: Request, @Res({ passthrough: true }) response: Response): Promise<void> {
    await this.auth.logout(tokenOf(request));
    response.clearCookie(COOKIE, options());
  }

  @SkipThrottle() // the site asks for all its visitors from one address
  @Get('me')
  @UseGuards(AuthGuard)
  me(@CurrentUser() user: Account): Account {
    return user;
  }
}
