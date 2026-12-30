import { Body, Controller, Post, Req, UseGuards } from '@nestjs/common';
import { IsEmail, IsString, MinLength } from 'class-validator';
import { AuthGuard } from './auth.guard';
import { MembersService } from './members.service';

export class LoginDto {
  @IsEmail()
  email: string;

  @IsString()
  @MinLength(8)
  password: string;
}

export class InviteDto {
  @IsString()
  fullName: string;

  @IsEmail()
  email: string;
}

@Controller('auth')
export class AuthController {
  constructor(private readonly members: MembersService) {}

  @Post('login')
  login(@Body() dto: LoginDto) {
    return this.members.login(dto);
  }

  @UseGuards(AuthGuard)
  @Post('me')
  me(@Req() request: any) {
    return this.members.profile(request.user.sub);
  }

  @UseGuards(AuthGuard)
  @Post('invite')
  invite(@Body() dto: InviteDto) {
    return this.members.invite(dto);
  }
}
