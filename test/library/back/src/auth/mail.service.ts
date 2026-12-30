import { Injectable } from '@nestjs/common';
import { createTransport } from 'nodemailer';

@Injectable()
export class MailService {
  private readonly post = createTransport({ host: 'mail' });

  async sendInvitation(to: string) {
    await this.post.sendMail({ to, subject: 'Welcome to the library' });
  }
}
